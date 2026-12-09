# -*- coding: utf-8 -*-
"""
van.py -- reader / writer / editor for Void Engine ``.van`` binary animation
files (BugBits / 虫虫大作战, Alder Games, 2010) and the paired ``.vant`` text
animation format.

Reverse-engineered layout (see ``research/van_format.md`` for the full
byte-level evidence)::

    +----------------------------------+
    | u32   nodeCount                  |   header, 4 bytes
    +----------------------------------+
    | repeat nodeCount times:          |
    |   +------------------------------+
    |   | u32 frameCount               |
    |   +------------------------------+
    |   | repeat frameCount times:     |
    |   |   f32 time                   |
    |   |   f32 rotX  f32 rotY  f32 rotZ    (radians, engine space)
    |   |   f32 posX  f32 posY  f32 posZ    (engine units)
    |   +------------------------------+
    +----------------------------------+
    | optional trailing bytes (2 files)|   preserved verbatim
    +----------------------------------+

So one keyframe record is exactly 28 bytes and one node block is
``4 + 28 * frameCount`` bytes.

Semantics (verified against ``tick_idle1.vant`` on the identical 38-node
``tick_idle2.van`` rig, 38/38 nodes exact to float32 epsilon):

* ``rot`` is an XYZ Euler triple in **radians**; ``pos`` is a local
  translation in model units.  ``pos`` is constant over the whole animation
  for ~97% of node/channel pairs - it is the bone's bind offset.
* ``.vant`` stores the *same* data in **degrees** in a mirrored (right-handed)
  frame.  Conversion used by the exporter::

      van.pos = (-vant.px,  vant.py,  vant.pz)
      van.rot = ( vant.rx, -vant.ry, -vant.rz) * pi/180

  i.e. an X-mirror: positions as polar vectors ``(-x, y, z)`` and rotations as
  axial vectors ``(x, -y, -z)``.  This is also the origin of the ``-0.0``
  (``00 00 00 80``) values that litter the files: negating float zero yields
  negative zero.  ``-0.0`` is **not** a "skip / unchanged" sentinel - it is
  genuine negative zero and must be preserved bit-exactly.

Public API
----------
    parse(src)                 -> Animation      (binary, from path/bytes/file)
    parse_file(path)           -> Animation
    parse_bytes(buf)           -> Animation
    parse_vant(src, fps=30.0)  -> Animation      (text animation)
    describe(src)              -> dict
    Animation                  to_bytes / save / scale_time / set_pose /
                               insert_frame / delete_frame / append_frame /
                               clone / to_vant_text / validate / stats
    NodeTrack                  per-node channel container (.times/.rot/.pos)
    VanFormatError

Pure stdlib + numpy.
"""

from __future__ import annotations

import math
import os
import struct
from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np

__all__ = [
    "Animation", "NodeTrack", "VanFormatError",
    "parse", "parse_file", "parse_bytes", "parse_vant", "describe",
    "HEADER_SIZE", "RECORD_SIZE", "RECORD_FLOATS", "DEG2RAD", "RAD2DEG",
    "VANT_HEADER",
]

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

HEADER_SIZE = 4          # u32 nodeCount
RECORD_SIZE = 28         # f32 time + 3 rot + 3 pos
RECORD_FLOATS = 7
FRAME_TIME_OFF = 0
ROT_OFF = 1              # floats 1..3
POS_OFF = 4              # floats 4..6

DEG2RAD = math.pi / 180.0
RAD2DEG = 180.0 / math.pi

VANT_HEADER = "**VOID_3DANIMATION"
VANT_SECTION_TAGS = ("*MESH", "*MODEL", "*ROOT", "*BONE")
VANT_CRLF = "\r\n"

# sanity bounds used while guessing block headers
_MAX_PLAUSIBLE_FRAMES = 100000


class VanFormatError(ValueError):
    """Raised when a buffer cannot be interpreted as a .van/.vant animation."""


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def _read_source(src) -> bytes:
    """Accept path / bytes / bytearray / memoryview / file object."""
    if isinstance(src, (bytes, bytearray, memoryview)):
        return bytes(src)
    if isinstance(src, (str, os.PathLike)):
        with open(os.fspath(src), "rb") as fh:
            return fh.read()
    if hasattr(src, "read"):
        data = src.read()
        return data if isinstance(data, bytes) else bytes(data)
    raise TypeError("parse() expects a path, bytes-like object or file object, "
                    "got %r" % (type(src),))


def _u32(buf: bytes, off: int) -> int:
    return struct.unpack_from("<I", buf, off)[0]


def _f32_array(buf: bytes, off: int, count: int) -> np.ndarray:
    """View ``count`` little-endian float32 starting at ``off``."""
    return np.frombuffer(buf, dtype="<f4", count=count, offset=off).astype(np.float32)


def _blocks_end(buf: bytes, off: int, count: int) -> int:
    """Return the offset just past ``count`` node blocks, raising on overrun."""
    n = len(buf)
    for i in range(count):
        if off + 4 > n:
            raise VanFormatError("truncated: node %d header beyond EOF" % i)
        fc = _u32(buf, off)
        if fc == 0 or fc > _MAX_PLAUSIBLE_FRAMES:
            raise VanFormatError("node %d has implausible frameCount %d" % (i, fc))
        off += 4 + fc * RECORD_SIZE
        if off > n:
            raise VanFormatError("truncated: node %d body beyond EOF" % i)
    return off


# --------------------------------------------------------------------------
# node track
# --------------------------------------------------------------------------

class NodeTrack:
    """Animation channels of a single node (bone / mesh / model root).

    Attributes
    ----------
    times : np.ndarray, shape (F,) float32
        Absolute keyframe time in seconds.  Strictly increasing, ``times[0]``
        is 0.0 in every shipped file.
    rot : np.ndarray, shape (F, 3) float32
        Local rotation as XYZ Euler angles in **radians** (engine space).
    pos : np.ndarray, shape (F, 3) float32
        Local translation in **model units** (engine space).
    name : str or None
        Node name, only available when the animation was parsed from a
        ``.vant`` file or when :meth:`Animation.attach_names` was used.  The
        binary format stores no names at all.
    """

    __slots__ = ("times", "rot", "pos", "name")

    def __init__(self, times, rot, pos, name: Optional[str] = None):
        self.times = np.asarray(times, dtype=np.float32).reshape(-1)
        self.rot = np.asarray(rot, dtype=np.float32).reshape(-1, 3)
        self.pos = np.asarray(pos, dtype=np.float32).reshape(-1, 3)
        self.name = name

    # -- container protocol ------------------------------------------------
    def __len__(self) -> int:
        return int(self.times.shape[0])

    def __repr__(self) -> str:
        return ("NodeTrack(name=%r, frames=%d, t=[%.4f..%.4f])"
                % (self.name, len(self), self.times[0] if len(self) else 0.0,
                   self.times[-1] if len(self) else 0.0))

    # -- convenience -------------------------------------------------------
    @property
    def pos_xyz(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        return self.pos[:, 0], self.pos[:, 1], self.pos[:, 2]

    @property
    def rot_xyz(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        return self.rot[:, 0], self.rot[:, 1], self.rot[:, 2]

    @property
    def pos_is_constant(self) -> bool:
        """True when the translation never changes (the usual rigid-bone case)."""
        return len(self) < 2 or bool(np.all(self.pos == self.pos[0]))

    def copy(self) -> "NodeTrack":
        return NodeTrack(self.times.copy(), self.rot.copy(), self.pos.copy(), self.name)

    # -- editing -----------------------------------------------------------
    def insert_frame(self, index: int, time: float,
                     rot: Optional[Sequence[float]] = None,
                     pos: Optional[Sequence[float]] = None) -> None:
        """Insert a keyframe before ``index`` (``index == len`` appends).

        Missing pose values are taken from the neighbouring frame so the
        animation does not pop.
        """
        f = len(self)
        index = int(index)
        if not 0 <= index <= f:
            raise IndexError("frame index %d out of range 0..%d" % (index, f))
        if f == 0:
            raise VanFormatError("cannot insert into an empty track")
        ref = min(index, f - 1)
        if rot is None:
            rot = self.rot[ref]
        if pos is None:
            pos = self.pos[ref]
        self.times = np.insert(self.times, index, np.float32(time)).astype(np.float32)
        self.rot = np.insert(self.rot, index, np.asarray(rot, np.float32), axis=0)
        self.pos = np.insert(self.pos, index, np.asarray(pos, np.float32), axis=0)

    def delete_frame(self, index: int) -> None:
        f = len(self)
        if not 0 <= index < f:
            raise IndexError("frame index %d out of range 0..%d" % (index, f - 1))
        if f <= 1:
            raise VanFormatError("cannot delete the last remaining frame")
        self.times = np.delete(self.times, index)
        self.rot = np.delete(self.rot, index, axis=0)
        self.pos = np.delete(self.pos, index, axis=0)

    def set_pose(self, frame: int,
                 pos: Optional[Sequence[float]] = None,
                 rot: Optional[Sequence[float]] = None,
                 time: Optional[float] = None) -> None:
        """Overwrite one frame's channels in place (no size change)."""
        if not 0 <= frame < len(self):
            raise IndexError("frame index %d out of range 0..%d" % (frame, len(self) - 1))
        if pos is not None:
            self.pos[frame] = np.asarray(pos, np.float32)
        if rot is not None:
            self.rot[frame] = np.asarray(rot, np.float32)
        if time is not None:
            self.times[frame] = np.float32(time)

    def scale_time(self, k: float) -> None:
        """Multiply every time stamp by ``k`` (``k < 1`` speeds the clip up)."""
        if not k > 0.0:
            raise ValueError("time scale must be > 0, got %r" % (k,))
        self.times = (self.times.astype(np.float64) * float(k)).astype(np.float32)


# --------------------------------------------------------------------------
# animation
# --------------------------------------------------------------------------

class Animation:
    """A parsed ``.van`` / ``.vant`` animation.

    Attributes
    ----------
    node_count : int
        Value of the header word.  This is the count the game engine trusts.
    nodes : list[NodeTrack]
    trailing : bytes
        Bytes after the last parsed node block, preserved verbatim so that
        :meth:`to_bytes` can always reproduce the input exactly.  Non-empty
        only for ``bee_flight.van`` (12 orphan blocks) and
        ``toxichero_walk.van`` (a spliced tail) in the retail data set.
    header_node_count : int
        Raw header word as found on disk (== ``node_count`` unless the file
        was repaired).
    source : str or None
    """

    def __init__(self, nodes: Optional[Iterable[NodeTrack]] = None,
                 node_count: Optional[int] = None,
                 trailing: bytes = b"",
                 header_node_count: Optional[int] = None,
                 source: Optional[str] = None):
        self.nodes: List[NodeTrack] = list(nodes or [])
        self.node_count = len(self.nodes) if node_count is None else int(node_count)
        self.trailing = bytes(trailing or b"")
        self.header_node_count = (self.node_count if header_node_count is None
                                  else int(header_node_count))
        self.source = source

    # -- container protocol ------------------------------------------------
    def __len__(self) -> int:
        return self.node_count

    def __iter__(self):
        return iter(self.nodes)

    def __getitem__(self, i) -> NodeTrack:
        return self.nodes[i]

    def __repr__(self) -> str:
        return ("<Animation %s nodes=%d frames=%s duration=%.4fs%s>"
                % (os.path.basename(self.source) if self.source else "(memory)",
                   self.node_count, self.frame_count, self.duration,
                   " +%dB trailing" % len(self.trailing) if self.trailing else ""))

    # -- timeline ----------------------------------------------------------
    @property
    def frame_counts(self) -> List[int]:
        return [len(n) for n in self.nodes]

    @property
    def frame_count(self) -> int:
        """Frame count of the shared timeline (0 when there are no nodes)."""
        return len(self.nodes[0]) if self.nodes else 0

    @property
    def frame_times(self) -> np.ndarray:
        """Timeline as float32 array (taken from node 0)."""
        if not self.nodes:
            return np.zeros(0, np.float32)
        return self.nodes[0].times

    @property
    def times(self) -> List[float]:
        return [float(t) for t in self.frame_times]

    @property
    def duration(self) -> float:
        t = self.frame_times
        return float(t[-1] - t[0]) if len(t) else 0.0

    @property
    def is_uniform_timeline(self) -> bool:
        """True when every node carries the very same time stamp list."""
        if not self.nodes:
            return True
        ref = self.nodes[0].times
        return all(len(n) == len(ref) and np.array_equal(n.times, ref)
                   for n in self.nodes[1:])

    # -- names -------------------------------------------------------------
    @property
    def names(self) -> List[Optional[str]]:
        return [n.name for n in self.nodes]

    def attach_names(self, names: Sequence[str]) -> "Animation":
        """Attach node names (e.g. taken from the matching ``.v3d``/``.vant``)."""
        if len(names) != len(self.nodes):
            raise ValueError("expected %d names, got %d" % (len(self.nodes), len(names)))
        for node, name in zip(self.nodes, names):
            node.name = str(name)
        return self

    def name(self, index: int) -> str:
        n = self.nodes[index]
        return n.name if n.name is not None else "#%d" % index

    # -- serialisation -----------------------------------------------------
    def to_bytes(self) -> bytes:
        """Serialise back to ``.van``.

        Byte-identical to the input for every unmodified animation in the
        retail data set (including the ``-0.0`` sign bits and the trailing
        bytes of the two irregular files).
        """
        out = bytearray()
        out += struct.pack("<I", self.header_node_count)
        for i, node in enumerate(self.nodes):
            f = len(node)
            if f <= 0:
                raise VanFormatError("node %d has no frames" % i)
            if node.rot.shape != (f, 3) or node.pos.shape != (f, 3) or node.times.shape != (f,):
                raise VanFormatError("node %d arrays are inconsistent with %d frames" % (i, f))
            out += struct.pack("<I", f)
            rec = np.empty((f, RECORD_FLOATS), dtype=np.float32)
            rec[:, 0] = node.times
            rec[:, 1:4] = node.rot
            rec[:, 4:7] = node.pos
            out += rec.astype("<f4", copy=False).tobytes()
        out += self.trailing
        return bytes(out)

    def save(self, path) -> int:
        data = self.to_bytes()
        with open(os.fspath(path), "wb") as fh:
            fh.write(data)
        return len(data)

    def to_vant_text(self) -> str:
        """Export as a ``.vant`` text animation (degrees, mirrored frame).

        The text format addresses keys by integer index, so the frame number
        is used as key.  Times are *not* stored in ``.vant``.
        """
        lines = [VANT_HEADER]
        for i, node in enumerate(self.nodes):
            kind = "*BONE"
            lines.append("%s %s" % (kind, node.name if node.name is not None else "node%d" % i))
            for f in range(len(node)):
                px, py, pz = (-float(node.pos[f][0]), float(node.pos[f][1]), float(node.pos[f][2]))
                rx, ry, rz = (float(node.rot[f][0]) * RAD2DEG,
                              -float(node.rot[f][1]) * RAD2DEG,
                              -float(node.rot[f][2]) * RAD2DEG)
                lines.append("*LOCALPOS %d,%s,%s,%s" % (f, _num(px), _num(py), _num(pz)))
                lines.append("*LOCALROT %d,%s,%s,%s" % (f, _num(rx), _num(ry), _num(rz)))
            lines.append("*")
        lines.append("**")
        return VANT_CRLF.join(lines) + VANT_CRLF

    # -- editing -----------------------------------------------------------
    def clone(self) -> "Animation":
        a = Animation([n.copy() for n in self.nodes], self.node_count,
                      self.trailing, self.header_node_count, self.source)
        return a

    def scale_time(self, k: float) -> "Animation":
        """Play the whole clip ``k`` times slower (``k > 1``) or faster.

        Fully supported: ``.van`` stores an explicit absolute time stamp in
        every 28-byte record, so nothing else has to be touched and no
        information is lost.  Returns ``self`` for chaining.
        """
        if not k > 0.0:
            raise ValueError("time scale must be > 0, got %r" % (k,))
        for node in self.nodes:
            node.scale_time(k)
        return self

    def set_frame_time(self, frame: int, time: float) -> "Animation":
        for node in self.nodes:
            node.set_pose(frame, time=time)
        return self

    def set_pose(self, frame: int, node: Optional[int] = None,
                 pos: Optional[Sequence[float]] = None,
                 rot: Optional[Sequence[float]] = None,
                 time: Optional[float] = None) -> "Animation":
        """Change one frame of one node (``node=None`` = every node)."""
        targets = self.nodes if node is None else [self.nodes[node]]
        for n in targets:
            n.set_pose(frame, pos=pos, rot=rot, time=time)
        return self

    def append_frame(self, time: Optional[float] = None) -> "Animation":
        """Append one keyframe to **every** node, holding the last pose.

        ``time`` defaults to ``last + (last - previous)``.
        """
        f = self.frame_count
        if f == 0:
            raise VanFormatError("cannot append to an empty animation")
        if time is None:
            t = self.frame_times
            dt = float(t[-1] - t[-2]) if f > 1 else 1.0 / 30.0
            time = float(t[-1]) + (dt if dt > 0 else 1.0 / 30.0)
        for n in self.nodes:
            n.insert_frame(len(n), time)
        return self

    def insert_frame(self, index: int, time: Optional[float] = None) -> "Animation":
        """Insert a keyframe at ``index`` into every node (holding the pose)."""
        f = self.frame_count
        if not 0 <= index <= f:
            raise IndexError("frame index %d out of range 0..%d" % (index, f))
        if f == 0:
            raise VanFormatError("cannot insert into an empty animation")
        t = self.frame_times
        if time is None:
            if index == 0:
                time = float(t[0]) - (float(t[1] - t[0]) if f > 1 else 1.0 / 30.0)
            elif index >= f:
                time = self.append_frame().frame_times[-1]
                return self
            else:
                time = 0.5 * (float(t[index - 1]) + float(t[index]))
        for n in self.nodes:
            n.insert_frame(index, time)
        return self

    def delete_frame(self, index: int) -> "Animation":
        """Remove frame ``index`` from every node."""
        for n in self.nodes:
            n.delete_frame(index)
        return self

    def needs_retime(self) -> bool:
        """True when time stamps are not strictly increasing."""
        t = self.frame_times
        return bool(np.any(np.diff(t.astype(np.float64)) <= 0))

    # -- diagnostics -------------------------------------------------------
    def validate(self) -> List[str]:
        """Return a list of problems (empty list == perfectly well formed)."""
        problems = []
        if self.node_count != self.header_node_count:
            problems.append("node_count %d != header_node_count %d"
                            % (self.node_count, self.header_node_count))
        if self.node_count != len(self.nodes):
            problems.append("node_count %d != len(nodes) %d"
                            % (self.node_count, len(self.nodes)))
        if not self.nodes:
            problems.append("animation has no nodes")
            return problems
        f = len(self.nodes[0])
        for i, n in enumerate(self.nodes):
            if len(n) != f:
                problems.append("node %d has %d frames, node 0 has %d" % (i, len(n), f))
            if n.times.shape[0] and not np.all(np.diff(n.times.astype(np.float64)) > 0):
                problems.append("node %d time stamps are not strictly increasing" % i)
            if n.times.shape[0] and float(n.times[0]) != 0.0:
                problems.append("node %d first time stamp is %r, expected 0.0"
                                % (i, float(n.times[0])))
            if not np.all(np.isfinite(n.times)) or not np.all(np.isfinite(n.rot)) \
                    or not np.all(np.isfinite(n.pos)):
                problems.append("node %d contains NaN/Inf" % i)
        if self.trailing:
            problems.append("%d trailing bytes after the last node block" % len(self.trailing))
        return problems

    def stats(self) -> dict:
        pos_const = sum(1 for n in self.nodes if n.pos_is_constant)
        return {
            "node_count": self.node_count,
            "frame_count": self.frame_count,
            "duration": self.duration,
            "fps_estimate": (self.frame_count - 1) / self.duration if self.duration else 0.0,
            "nodes_with_constant_pos": pos_const,
            "uniform_timeline": self.is_uniform_timeline,
            "trailing_bytes": len(self.trailing),
            "first_time": float(self.frame_times[0]) if self.frame_count else 0.0,
            "last_time": float(self.frame_times[-1]) if self.frame_count else 0.0,
        }

    def orphan_block_offsets(self) -> List[Tuple[int, int]]:
        """Scan ``trailing`` for well-formed node blocks that the header
        ignores.  Returns ``[(offset_in_trailing, frame_count), ...]``.
        """
        out = []
        buf = self.trailing
        n = len(buf)
        off = 0
        while off + 4 <= n:
            fc = _u32(buf, off)
            if fc == 0 or fc > _MAX_PLAUSIBLE_FRAMES or off + 4 + fc * RECORD_SIZE > n:
                off += 4
                continue
            out.append((off, fc))
            off += 4 + fc * RECORD_SIZE
        return out


def _num(v: float) -> str:
    """Format a float the way the game's own exporter does (shortest form)."""
    if v == 0.0:
        return "0"
    return repr(float(np.float32(v)))


# --------------------------------------------------------------------------
# .van parsing
# --------------------------------------------------------------------------

def parse_bytes(buf: bytes, source: Optional[str] = None) -> Animation:
    """Parse a ``.van`` binary animation from ``bytes``."""
    buf = bytes(buf)
    n = len(buf)
    if n < HEADER_SIZE + 4 + RECORD_SIZE:
        raise VanFormatError("file too small to be a .van animation (%d bytes)" % n)

    header_node_count = _u32(buf, 0)
    node_count = header_node_count
    fallback = False
    try:
        end = _blocks_end(buf, HEADER_SIZE, node_count)
    except VanFormatError:
        # header count is bogus - recover by walking blocks until they stop
        # making sense, then trust what we recovered.
        end = HEADER_SIZE
        recovered = 0
        while end + 4 <= n:
            fc = _u32(buf, end)
            if fc == 0 or fc > _MAX_PLAUSIBLE_FRAMES or end + 4 + fc * RECORD_SIZE > n:
                break
            end += 4 + fc * RECORD_SIZE
            recovered += 1
        if recovered == 0:
            raise
        node_count = recovered
        fallback = True

    nodes: List[NodeTrack] = []
    off = HEADER_SIZE
    for _ in range(node_count):
        fc = _u32(buf, off)
        off += 4
        flat = _f32_array(buf, off, fc * RECORD_FLOATS)
        off += fc * RECORD_SIZE
        rec = flat.reshape(fc, RECORD_FLOATS)
        nodes.append(NodeTrack(rec[:, FRAME_TIME_OFF].copy(),
                               rec[:, ROT_OFF:ROT_OFF + 3].copy(),
                               rec[:, POS_OFF:POS_OFF + 3].copy()))

    anim = Animation(nodes, node_count=node_count, trailing=buf[off:],
                     header_node_count=header_node_count, source=source)
    if fallback:
        anim._recovered = True
    return anim


def parse_file(path) -> Animation:
    """Parse a ``.van`` file from disk."""
    p = os.fspath(path)
    a = parse_bytes(_read_source(p), source=p)
    return a


def parse(src) -> Animation:
    """Parse a ``.van`` animation from a path, bytes, or file object."""
    if isinstance(src, (str, os.PathLike)):
        return parse_file(src)
    return parse_bytes(_read_source(src))


# --------------------------------------------------------------------------
# .vant parsing / writing
# --------------------------------------------------------------------------

def parse_vant(src, fps: float = 30.0, source: Optional[str] = None) -> Animation:
    """Parse a ``.vant`` text animation into the same :class:`Animation` model.

    The text format is sparse: every ``*LOCALPOS`` / ``*LOCALROT`` line starts
    with an integer *key index* (a frame number), and different nodes may in
    principle use different key sets.  Key numbers are converted to seconds
    with ``key / fps`` and the values are converted from degrees + mirrored
    frame into engine space, so the result is directly comparable with a
    ``.van`` parse.
    """
    raw = _read_source(src)
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if not lines or not lines[0].startswith("**VOID_3DANIMATION"):
        raise VanFormatError("missing '**VOID_3DANIMATION' header")

    sections = []          # list of dict(kind, name, pos{key:vec}, rot{key:vec})
    cur = None
    for lineno, line in enumerate(lines[1:], start=2):
        line = line.strip()
        if not line or not line.startswith("*"):
            continue
        if line.startswith("**"):
            break
        parts = line.split(" ", 1)
        tag = parts[0]
        if tag in VANT_SECTION_TAGS:
            cur = {"kind": tag, "name": parts[1].strip() if len(parts) > 1 else "",
                   "pos": {}, "rot": {}}
            sections.append(cur)
            continue
        if tag in ("*LOCALPOS", "*LOCALROT"):
            if cur is None:
                raise VanFormatError("line %d: %s outside any section" % (lineno, tag))
            payload = line[len(tag):].strip()
            try:
                fields = [float(x) for x in payload.split(",")]
            except ValueError:
                raise VanFormatError("line %d: bad number list %r" % (lineno, payload))
            if len(fields) != 4:
                raise VanFormatError("line %d: expected 4 comma fields, got %d"
                                     % (lineno, len(fields)))
            key = int(round(fields[0]))
            vec = tuple(fields[1:4])
            (cur["pos"] if tag == "*LOCALPOS" else cur["rot"])[key] = vec
            continue
        # any other *TAG is ignored (e.g. the trailing bare '*')

    if not sections:
        raise VanFormatError("no *MESH/*MODEL/*ROOT/*BONE sections found")

    nodes: List[NodeTrack] = []
    for s in sections:
        keys = sorted(set(s["pos"]) | set(s["rot"]))
        if not keys:
            keys = [0]
        f = len(keys)
        times = np.array([k / float(fps) for k in keys], dtype=np.float32)
        rot = np.zeros((f, 3), np.float32)
        pos = np.zeros((f, 3), np.float32)
        for i, k in enumerate(keys):
            px, py, pz = s["pos"].get(k, (0.0, 0.0, 0.0))
            rx, ry, rz = s["rot"].get(k, (0.0, 0.0, 0.0))
            pos[i] = (-px, py, pz)                                   # engine space
            rot[i] = (rx * DEG2RAD, -ry * DEG2RAD, -rz * DEG2RAD)    # deg -> rad
        nodes.append(NodeTrack(times, rot, pos, name=s["name"]))

    return Animation(nodes, node_count=len(nodes), source=source)


# --------------------------------------------------------------------------
# convenience
# --------------------------------------------------------------------------

def describe(src) -> dict:
    """One-shot summary of a ``.van`` or ``.vant`` file."""
    if isinstance(src, (str, os.PathLike)) and os.fspath(src).lower().endswith(".vant"):
        anim = parse_vant(src)
    else:
        anim = parse(src)
    d = anim.stats()
    d["problems"] = anim.validate()
    if isinstance(src, (str, os.PathLike)):
        d["path"] = os.fspath(src)
        d["size"] = os.path.getsize(os.fspath(src))
    return d
