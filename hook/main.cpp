// BugBits Hook Framework v0.2
// d3d9 代理 DLL：注入游戏进程，钩 EndScene，画覆盖层（自定义着色器渲染文字）
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d9.h>
#include <stdio.h>
#include <stdarg.h>
#include <math.h>
#include <string.h>

#define MAX_VAL 2048
static DWORD g_valCand[MAX_VAL] = { 0 };
static int   g_valCount = 0;

// ---- 前置声明（供早期代码使用）----
static void Log(const char* fmt, ...);
static bool ReadablePtr(const void* p);
static float Rand01();
static DWORD g_damageTarget;
static void LoadBugExtras();
static void InstallAttackHook();
static void InstallSpawnHook();
static void InstallTickHooks();
static void ConPrint(const char* fmt, ...);
static DWORD Rd(DWORD base, int off, DWORD dflt);
static void CmdLanes();
static void CmdLaneClear();
static void CmdBugTable();
static void CmdNectar();
static void CmdNectarAddr();
static void CmdGiface();
static void CmdNFind(float want);
static void CmdNSnap();
static void ValScan(float target, bool asFloat);
static void ValRefine(float target, bool asFloat);
static void CmdNBond(float val);
static void CmdNTest(DWORD addr);
static volatile LONG g_trapActive;
static void CmdNTrap();
static void CmdNLog(int on);
static void CmdNIndex();
static void CmdNVt();
static void ScanForIntAt184(int want);
static void CmdNPath();
static void TrapReport();
static void UnitPanelSet(bool on);
static void RunAction(int action);
static void LoadAuras();
static void LoadSpawnRules();
static void LevelEndCheck();
static void InstallLevelEndHooks();
static void LoadHookCfg();
static void InstallSpecialRangedHook();
static void InstallBlobProbe();
static void InstallFontProbe();
static void InstallDrawProbe();
static void SetAutogen(bool on);
static void NoteSpawnName(const char* nm);
extern "C" void __cdecl C_ApplySpawnRules();
static void AuraTick();
static void DrawAuras(IDirect3DDevice9* dev, int vpW, int vpH);
static void NoteUnit(DWORD p);
static struct AuraDef* AuraCovering(DWORD p, int type, DWORD* ownerOut);

static int  g_cheatOffX = 0, g_cheatOffY = 0;   // 作弊面板偏移
static int  g_unitOffX  = 0, g_unitOffY  = 0;   // 单位面板偏移
static int  g_unitX = 0, g_unitY = 0, g_unitW = 0, g_unitH = 0;  // 单位面板矩形
static int  g_consoleOffX = 0, g_consoleOffY = 0;  // 控制台偏移
static int  g_consoleX = 0, g_consoleY = 0, g_consoleW = 0, g_consoleH = 0;
static int  g_dragPanel = 0;                    // 0=无 1=作弊 2=单位 3=控制台
static int  g_dragLastX = 0, g_dragLastY = 0;

static int ClampI(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

// 把面板矩形限制在视口内
static void ClampPanel(int vpW, int vpH, int* x, int* y, int w, int h)
{
    int maxX = vpW - w - 8; if (maxX < 8) maxX = 8;
    int maxY = vpH - h - 8; if (maxY < 8) maxY = 8;
    *x = ClampI(*x, 8, maxX);
    *y = ClampI(*y, 8, maxY);
}
static void KeepRunSet(bool on);
static void BorderlessSet(bool on);
static float NectarNow();
static DWORD NectarAuto();
static DWORD FindByVtable(DWORD vtable, DWORD* out, int maxOut);
static void NectarTick();
static void NectarSpend(float cost);
static void NectarLoad();
static void CmdNCheck();
static bool GetClientCursor(int* cx, int* cy);
static void LoadUnitDefs();
static void LoadProfileLocks();
static void SortUnitsByLock();
static void CheckProfileReload();
static void CjkAddText(const wchar_t* s);

static const wchar_t* g_btnCN[] = {
    L"秒杀敌军", L"全体治疗",
    L"血量5000", L"血量100",
    L"自动复活", L"关闭复活",
    L"重新扫描", L"无敌模式",
    L"全部重置", L"光环显示",
};
static const int g_btnCNCount = sizeof(g_btnCN) / sizeof(g_btnCN[0]);

static void BuildCjkAtlas(IDirect3DDevice9* dev);
static void DrawStrCN(IDirect3DDevice9* dev, int x, int y, const wchar_t* text, DWORD color);
static void DrawTextW(IDirect3DDevice9* dev, int x, int y, const wchar_t* text, DWORD color);
static void UnitPanelUpdate(int vpW);
static void UnitPanelDraw(IDirect3DDevice9* dev, int vpW, int vpH);
static int DoSpawn(const char* name, int faction, int lane);
static bool InstallInlineHook(DWORD target, int copyLen, void* hookFn, void** trampOut);
extern "C" void __cdecl C_OnDamage(float* pdmg);

#pragma comment(lib, "d3d9.lib")
#pragma comment(lib, "user32.lib")
#pragma comment(lib, "gdi32.lib")

// ---------------------------------------------------------------- 类型
typedef IDirect3D9* (WINAPI* PFN_CREATE9)(UINT);
typedef HRESULT(WINAPI* PFN_CREATEDEVICE)(IDirect3D9*, UINT, UINT, HWND, DWORD, D3DPRESENT_PARAMETERS*, IDirect3DDevice9**);
typedef HRESULT(WINAPI* PFN_ENDSCENE)(IDirect3DDevice9*);
typedef HRESULT(WINAPI* PFN_CREATE9EX)(UINT, IDirect3D9Ex**);
typedef HRESULT(WINAPI* PFN_D3DCOMPILE)(LPCVOID, SIZE_T, LPCSTR, const void*, void*,
                                        LPCSTR, LPCSTR, DWORD, DWORD, void**, void**);

// ---------------------------------------------------------------- 状态
static PFN_CREATE9        g_realCreate9 = nullptr;
static PFN_CREATEDEVICE   g_origCreateDevice = nullptr;
static PFN_ENDSCENE       g_origEndScene = nullptr;
static IDirect3DDevice9*  g_dev = nullptr;

static IDirect3DTexture9* g_fontTex = nullptr;
static IDirect3DVertexShader9* g_vs = nullptr;
static IDirect3DPixelShader9*  g_ps = nullptr;
static bool  g_ready = false;          // 字体与着色器是否就绪
static bool  g_overlay = false;   // 默认隐藏，按 F1 显示
static unsigned long long g_frames = 0;
static float g_fps = 0.f;
static DWORD g_lastTick = 0;
static int   g_lastFrames = 0;

static const DWORD DEMO_ADDR = 0x5CA200;
static const DWORD DEMO_MAGIC = 0xB16B1755;
static bool  g_wrote = false;
static DWORD g_readBack = 0;
static bool  g_wantShot = false;
static char  g_msg[128] = "";
static volatile DWORD g_projCalls = 0;      // 弹丸生成被调用次数
static void* g_projTramp = nullptr;         // 跳板
static bool  g_projHooked = false;

static volatile DWORD g_dmgCalls = 0;        // 伤害函数调用次数
static float g_dmgMul = 1.0f;                // 伤害倍率
static void* g_dmgTramp = nullptr;
static bool  g_dmgHooked = false;

static const DWORD NEWBUG_ADDR = 0x4B1EA0;
static const int   NEWBUG_LEN = 7;
static void* g_newBugTramp = nullptr;
static bool  g_newBugHooked = false;
static volatile DWORD g_newBugCalls = 0;
static volatile DWORD g_lastBugType = 0;
static void* g_lastBugObj = nullptr;
static volatile DWORD g_interpObj = 0;        // 缓存的 cInterpreter 指针
static volatile DWORD g_i18 = 0, g_i20 = 0, g_i24 = 0, g_i28 = 0, g_i2C = 0, g_i44 = 0;
static int   g_dmgMode = 0;                  // 0=1x 1=5x 2=0.1x 3=0x
static const float DMG_MODES[4] = { 1.0f, 5.0f, 0.1f, 0.0f };

// ---------------------------------------------------------------- 单位战斗属性表
// data\scripts\bug_extras.vsc，每行：类型名 key=value ...
#define MAX_EXTRA 64
struct BugExtra
{
    char  name[32];
    float crit;
    float critMult;
    float lifesteal;
    float aura;
};
static BugExtra g_extras[MAX_EXTRA];
static int g_extraCount = 0;
static volatile DWORD g_curAttacker = 0;      // FUN_004a8840 的 this
static float g_lifesteal = 0.0f;        // 全局吸血比例 0~1
static volatile DWORD g_curTarget = 0;  // 本次伤害的目标
static volatile float g_healTotal = 0.0f;
static volatile DWORD g_healHits = 0;
static volatile DWORD g_healLogs = 0;
static volatile float g_healAlly = 0.0f;   // 我方吸血量
static volatile float g_healEnemy = 0.0f;  // 敌方吸血量
static volatile DWORD g_extraCritHits = 0;
static volatile DWORD g_atkFound = 0;
static volatile DWORD g_atkMiss = 0;

// ---------------------------------------------------------------- 矩阵捕获
typedef HRESULT(WINAPI* PFN_SETTRANSFORM)(IDirect3DDevice9*, D3DTRANSFORMSTATETYPE, const D3DMATRIX*);
static PFN_SETTRANSFORM g_origSetTransform = nullptr;
static float g_viewM[16] = { 0 };
static float g_projM[16] = { 0 };
static bool  g_haveView = false, g_haveProj = false;

static HRESULT WINAPI Hook_SetTransform(IDirect3DDevice9* d, D3DTRANSFORMSTATETYPE st,
                                        const D3DMATRIX* m)
{
    if (m)
    {
        if (st == D3DTS_VIEW)       { memcpy(g_viewM, m, sizeof(float) * 16); g_haveView = true; }
        else if (st == D3DTS_PROJECTION) { memcpy(g_projM, m, sizeof(float) * 16); g_haveProj = true; }
    }
    return g_origSetTransform ? g_origSetTransform(d, st, m) : E_FAIL;
}

// ---------------------------------------------------------------- 光环系统
// 配置文件 data\scripts\bug_auras.vsc
//   每行： <单位类型> <类型1-5> <半径> <数值> [%|flat]
//   类型：1=每秒治疗友军  2=友军伤害加成  3=友军受伤减免
//         4=每秒伤害敌军  5=敌军伤害削弱
//   一个单位可以有多行（多光环叠加）
struct AuraDef
{
    char  unit[24];
    int   type;        // 1..5
    float radius;
    float value;
    int   percent;     // 1=按百分比
};

#define MAX_AURA 96
static AuraDef g_auras[MAX_AURA];
static int     g_auraCount = 0;
static bool    g_auraVis = false;
static float   g_auraHeal = 0.0f;
static float   g_auraDmg = 0.0f;
static DWORD   g_auraTicks = 0;

// 最近见过的单位（由伤害钩子登记）
struct KnownUnit
{
    DWORD ptr;
    DWORD seen;
    int   side;
};
#define MAX_KNOWN 192
static KnownUnit g_known[MAX_KNOWN];
static int       g_knownCount = 0;

// ---------------------------------------------------------------- 崩溃日志
// 游戏自己崩掉时，把异常代码/地址/寄存器写进 hook_log.txt，好定位问题
static LONG WINAPI CrashHandler(EXCEPTION_POINTERS* ep)
{
    if (!ep || !ep->ExceptionRecord) return EXCEPTION_CONTINUE_SEARCH;
    EXCEPTION_RECORD* r = ep->ExceptionRecord;
    CONTEXT* c = ep->ContextRecord;

    Log("========== GAME CRASH ==========");
    Log("[crash] code=%08X addr=%p flags=%08X",
        r->ExceptionCode, r->ExceptionAddress, r->ExceptionFlags);
    if (r->NumberParameters >= 2)
    {
        Log("[crash] info0=%08X info1=%08X",
            r->ExceptionInformation[0], r->ExceptionInformation[1]);
    }
    if (c)
    {
        Log("[crash] eip=%08X esp=%08X ebp=%08X",
            c->Eip, c->Esp, c->Ebp);
        Log("[crash] eax=%08X ebx=%08X ecx=%08X edx=%08X",
            c->Eax, c->Ebx, c->Ecx, c->Edx);
        Log("[crash] esi=%08X edi=%08X", c->Esi, c->Edi);
        // 栈上前 12 个 dword，便于回溯调用者
        char line[256] = { 0 };
        DWORD* sp = (DWORD*)c->Esp;
        for (int i = 0; i < 12; ++i)
        {
            int n = (int)strlen(line);
            if (!ReadablePtr((void*)(sp + i))) break;
            sprintf_s(line + n, sizeof(line) - n, "%08X ", sp[i]);
        }
        Log("[crash] stack: %s", line);
    }
    Log("[crash] auraCount=%d known=%d auraVis=%d",
        g_auraCount, g_knownCount, (int)g_auraVis);
    Log("================================");
    return EXCEPTION_CONTINUE_SEARCH;
}

static bool UnitAlive(DWORD p)
{
    if (!p || p < 0x01000000) return false;
    if (!ReadablePtr((void*)(p + 0x448))) return false;
    float hp = *(float*)(p + 0x440);
    return hp > 0.0f && hp < 1e7f;
}

static void NoteUnit(DWORD p)
{
    if (!UnitAlive(p)) return;
    DWORD now = GetTickCount();
    for (int i = 0; i < g_knownCount; ++i)
    {
        if (g_known[i].ptr == p)
        {
            g_known[i].seen = now;
            g_known[i].side = *(int*)(p + 0x438);
            return;
        }
    }
    if (g_knownCount >= MAX_KNOWN) g_knownCount = 0;   // 满了就重来
    g_known[g_knownCount].ptr = p;
    g_known[g_knownCount].seen = now;
    g_known[g_knownCount].side = *(int*)(p + 0x438);
    ++g_knownCount;
}

static void UnitPos(DWORD p, float* x, float* y, float* z)
{
    *x = *y = *z = 0.0f;
    if (!p || !ReadablePtr((void*)(p + 0x258))) return;
    float fx = *(float*)(p + 0x24C);
    float fy = *(float*)(p + 0x250);
    float fz = *(float*)(p + 0x254);
    // 过滤 NaN / 无穷 / 离谱坐标，避免投影出 NaN 画坏图
    if (!(fx > -1e6f && fx < 1e6f)) return;
    if (!(fy > -1e6f && fy < 1e6f)) return;
    if (!(fz > -1e6f && fz < 1e6f)) return;
    *x = fx; *y = fy; *z = fz;
}

static float UnitDist2(DWORD a, DWORD b)
{
    float ax, ay, az, bx, by, bz;
    UnitPos(a, &ax, &ay, &az);
    UnitPos(b, &bx, &by, &bz);
    // 必须算三维距离：只算水平面的话，悬空/高地单位会被误判在圈内，
    // 表现就是光环「上下方向被拉得很长」。
    float dx = ax - bx, dy = ay - by, dz = az - bz;
    return dx * dx + dy * dy + dz * dz;
}

static const char* UnitNameOf(DWORD p)
{
    DWORD np = *(DWORD*)(p + 0x3DC);
    if (!np || !ReadablePtr((void*)np)) return "";
    const char* nm = (const char*)np;
    int k = 0;
    for (; k < 24 && nm[k]; ++k)
    {
        char c = nm[k];
        bool ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                  (c >= '0' && c <= '9') || c == '_';
        if (!ok) return "";
    }
    return (k >= 2) ? nm : "";
}

static void LoadAuras()
{
    g_auraCount = 0;
    char base[MAX_PATH], path[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(path, "%sdata\\scripts\\bug_auras.vsc", base);

    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") != 0 || !f)
    {
        Log("[aura] no bug_auras.vsc");
        return;
    }
    char line[256];
    while (fgets(line, sizeof(line), f))
    {
        char* q = line;
        if ((unsigned char)q[0] == 0xEF) q += 3;
        while (*q == ' ' || *q == '\t') ++q;
        if (*q == '#' || *q == ';' || *q == '\r' || *q == '\n' || !*q) continue;

        char unit[24] = { 0 }, mode[8] = { 0 };
        int type = 0;
        float radius = 0.0f, value = 0.0f;
        int n = sscanf_s(q, "%23s %d %f %f %7s", unit, (unsigned)sizeof(unit),
                         &type, &radius, &value, mode, (unsigned)sizeof(mode));
        if (n < 4) continue;
        if (type < 1 || type > 5) continue;
        if (!(radius > 0.0f && radius < 2000.0f)) continue;      // 过滤 NaN / 离谱半径
        if (!(value > -1e6f && value < 1e6f)) continue;          // 过滤 NaN / 离谱数值
        if (g_auraCount >= MAX_AURA) break;

        AuraDef* a = &g_auras[g_auraCount++];
        strcpy_s(a->unit, unit);
        a->type = type;
        a->radius = radius;
        a->value = value;
        a->percent = (n >= 5 && (mode[0] == '%' || _stricmp(mode, "pct") == 0)) ? 1 : 0;
    }
    fclose(f);
    Log("[aura] loaded %d aura defs", g_auraCount);
    for (int i = 0; i < g_auraCount && i < 12; ++i)
        Log("[aura]  %-16s type=%d r=%.0f v=%.1f %s", g_auras[i].unit, g_auras[i].type,
            g_auras[i].radius, g_auras[i].value, g_auras[i].percent ? "%" : "flat");
}

// 某个单位类型的光环定义（可能多条）
static AuraDef* AuraFor(const char* unitName, int type)
{
    if (!unitName || !*unitName) return nullptr;
    for (int i = 0; i < g_auraCount; ++i)
        if (g_auras[i].type == type && strcmp(g_auras[i].unit, unitName) == 0)
            return &g_auras[i];
    return nullptr;
}

// 判断 p 是否在某光环 owner 的范围内（side 相同=友军，不同=敌军）
static AuraDef* AuraCovering(DWORD p, int type, DWORD* ownerOut)
{
    if (!UnitAlive(p)) return nullptr;
    int side = *(int*)(p + 0x438);
    for (int i = 0; i < g_knownCount; ++i)
    {
        DWORD o = g_known[i].ptr;
        if (!UnitAlive(o) || o == p) continue;
        if (!ReadablePtr((void*)(o + 0x43C))) continue;
        const char* nm = UnitNameOf(o);
        if (!nm || nm[0] == 0) continue;
        AuraDef* a = AuraFor(nm, type);
        if (!a) continue;
        int oside = *(int*)(o + 0x438);
        bool friendly = (oside == side);
        // 1,2,3 只作用于友军；4,5 作用于敌军
        if ((type <= 3) != friendly) continue;
        float d2 = UnitDist2(p, o);
        if (d2 <= a->radius * a->radius)
        {
            if (ownerOut) *ownerOut = o;
            return a;
        }
    }
    return nullptr;
}

// 每秒结算：治疗友军 / 伤害敌军
static void AuraTick()
{
    if (g_auraCount == 0) return;
    static DWORD last = 0;
    DWORD now = GetTickCount();
    if (last == 0) { last = now; return; }
    if (now - last < 250) return;
    float dt = (float)(now - last) / 1000.0f;
    last = now;
    ++g_auraTicks;
    if (dt > 0.5f) dt = 0.5f;

    for (int i = 0; i < g_knownCount; ++i)
    {
        DWORD u = g_known[i].ptr;
        if (!UnitAlive(u)) continue;
        const char* nm = UnitNameOf(u);
        if (!nm || !*nm) continue;

        // 该单位本身是光环源：结算 1/4 类
        for (int k = 0; k < g_auraCount; ++k)
        {
            AuraDef* a = &g_auras[k];
            if (strcmp(a->unit, nm) != 0) continue;
            if (a->type != 1 && a->type != 4) continue;

            int oside = *(int*)(u + 0x438);
            if (!(a->radius == a->radius) || !(a->value == a->value)) continue;
            float r2 = a->radius * a->radius;
            for (int j = 0; j < g_knownCount; ++j)
            {
                DWORD t = g_known[j].ptr;
                if (t == u || !UnitAlive(t)) continue;
                int tside = *(int*)(t + 0x438);
                bool friendly = (tside == oside);
                if (a->type == 1 && !friendly) continue;    // 治疗友军
                if (a->type == 4 && friendly) continue;     // 伤害敌军
                if (UnitDist2(u, t) > r2) continue;

                if (a->type == 1)
                {
                    float hp = *(float*)(t + 0x440), mx = *(float*)(t + 0x3EC);
                    if (hp <= 0.0f || mx <= 0.0f || hp >= mx) continue;
                    float add = a->value * dt;
                    float v = hp + add;
                    if (v > mx) v = mx;
                    *(float*)(t + 0x440) = v;
                    g_auraHeal += (v - hp);
                }
                else
                {
                    float hp = *(float*)(t + 0x440);
                    if (hp <= 0.0f) continue;
                    float dmg = a->value * dt;
                    if (dmg <= 0.0f) continue;
                    float v = hp - dmg;
                    // 关键：游戏只在它自己的伤害函数里判死。我们直接把血写成 0 会得到
                    // 一个"0 血但没死"的单位——游戏认为它已死所以不再选它当目标，
                    // 它又不会真正死亡（只能被远程/溅射擦到）。所以最低保留 1 点血，
                    // 让它保持可被选中、由正常攻击收尾。
                    if (v < 1.0f) v = 1.0f;
                    if (v >= hp) continue;
                    g_auraDmg += (hp - v);
                    *(float*)(t + 0x440) = v;
                }
            }
        }
    }
}


static BugExtra* FindExtra(const char* name)
{
    if (!name) return nullptr;
    for (int i = 0; i < g_extraCount; ++i)
        if (strcmp(g_extras[i].name, name) == 0) return &g_extras[i];
    return nullptr;
}

static void LoadBugExtras()
{
    g_extraCount = 0;
    char path[MAX_PATH];
    GetModuleFileNameA(nullptr, path, MAX_PATH);
    char* slash = strrchr(path, '\\');
    if (slash) *(slash + 1) = 0;
    strcat_s(path, "data\\scripts\\bug_extras.vsc");

    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") != 0 || !f) { Log("[extra] not found: %s", path); return; }

    char line[256];
    while (fgets(line, sizeof(line), f) && g_extraCount < MAX_EXTRA)
    {
        char* p = line;
        if ((unsigned char)p[0] == 0xEF && (unsigned char)p[1] == 0xBB && (unsigned char)p[2] == 0xBF)
            p += 3;
        while (*p == ' ' || *p == '\t') ++p;
        if (*p == '#' || *p == ';' || *p == '\r' || *p == '\n' || !*p) continue;

        char name[32] = { 0 };
        int k = 0;
        while (*p && *p != ' ' && *p != '\t' && k < 31) name[k++] = *p++;
        if (k < 2) continue;

        BugExtra e;
        ZeroMemory(&e, sizeof(e));
        strcpy_s(e.name, name);

        char* ctx = nullptr;
        char* tok = strtok_s(p, " \t\r\n", &ctx);
        while (tok)
        {
            char key[24] = { 0 };
            const char* eq = strchr(tok, '=');
            if (eq)
            {
                int kn = (int)(eq - tok); if (kn > 23) kn = 23;
                memcpy(key, tok, kn);
                float v = (float)atof(eq + 1);
                if (_stricmp(key, "crit") == 0)           e.crit = v;
                else if (_stricmp(key, "critmult") == 0)  e.critMult = v;
                else if (_stricmp(key, "lifesteal") == 0) e.lifesteal = v / 100.0f;   // 文件里是百分比
                else if (_stricmp(key, "aura") == 0)      e.aura = v;
            }
            tok = strtok_s(nullptr, " \t\r\n", &ctx);
        }
        if (e.critMult < 1.0f) e.critMult = 2.0f;
        g_extras[g_extraCount++] = e;
    }
    fclose(f);
    Log("[extra] loaded %d types", g_extraCount);
    for (int i = 0; i < g_extraCount; ++i)
        Log("[extra]  %-16s crit=%.0f%% x%.1f  lifesteal=%.0f%%  aura=%.0f",
            g_extras[i].name, g_extras[i].crit, g_extras[i].critMult,
            g_extras[i].lifesteal * 100.0f, g_extras[i].aura);
}

// 校验一个指针是否是活着的单位，并返回其类型名
static const char* UnitTypeName(DWORD p, DWORD exclude)
{
    if (!p || p == exclude || p < 0x01000000) return nullptr;
    if (!ReadablePtr((void*)p) || !ReadablePtr((void*)(p + 0x444))) return nullptr;
    DWORD np = *(DWORD*)(p + 0x3DC);
    if (!np || !ReadablePtr((void*)np)) return nullptr;
    const char* nm = (const char*)np;
    int len = 0;
    for (; len < 24; ++len)
    {
        char c = nm[len];
        if (!c) break;
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
              (c >= '0' && c <= '9') || c == '_')) return nullptr;
    }
    if (len < 2) return nullptr;
    float hp = *(float*)(p + 0x440);
    if (hp <= 0.0f || hp > 1e7f) return nullptr;
    return nm;
}

extern "C" void __cdecl C_OnDamage(float* pdmg)
{
    if (!pdmg) return;
    float dmg = *pdmg;
    DWORD atk = g_curAttacker;
    const char* nm = UnitTypeName(atk, g_damageTarget);
    if (!nm) { ++g_atkMiss; *pdmg = dmg; return; }
    ++g_atkFound;

    BugExtra* ex = FindExtra(nm);
    float out = dmg;
    if (ex && ex->crit > 0.01f && Rand01() * 100.0f < ex->crit)
    {
        ++g_extraCritHits;
        Log("[crit] %s x%.1f", ex->name, ex->critMult);
        out = dmg * ex->critMult;
    }
    *pdmg = out;

    // ---- 光环：登记双方 ----
    NoteUnit(atk);
    if (g_curTarget) NoteUnit(g_curTarget);

    // 类型2：友军伤害加成（攻击者在某光环内）
    AuraDef* buff = AuraCovering(atk, 2, nullptr);
    if (buff)
    {
        if (buff->percent) *pdmg *= (1.0f + buff->value / 100.0f);
        else               *pdmg += buff->value;
    }
    // 类型3：友军受伤减免（目标在某光环内）
    if (g_curTarget)
    {
        AuraDef* red = AuraCovering(g_curTarget, 3, nullptr);
        if (red)
        {
            if (red->percent) *pdmg *= (1.0f - red->value / 100.0f);
            else              *pdmg -= red->value;
            if (*pdmg < 0.0f) *pdmg = 0.0f;
        }
    }
    // 类型5：敌军伤害削弱（攻击者在敌方光环内）
    AuraDef* weak = AuraCovering(atk, 5, nullptr);
    if (weak)
    {
        if (weak->percent) *pdmg *= (1.0f - weak->value / 100.0f);
        else              *pdmg -= weak->value;
        if (*pdmg < 0.0f) *pdmg = 0.0f;
    }

    // ---- 吸血：目标必须是敌人（阵营不同），治疗出手的单位 ----
    float ls = g_lifesteal;
    if (ex && ex->lifesteal > 0.001f) ls = ex->lifesteal;      // 单位自带优先
    if (ls > 0.001f && out > 0.0f)
    {
        DWORD tgt = g_curTarget;
        bool hostile = false;
        if (tgt && atk && ReadablePtr((void*)(tgt + 0x448)) &&
            ReadablePtr((void*)(atk + 0x448)))
        {
            int atkSide = *(int*)(atk + 0x438);
            int tgtSide = *(int*)(tgt + 0x438);
            hostile = (atkSide != tgtSide);      // 打的是敌对目标就吸血（双方通用）
        }
        if (hostile)
        {
            float hp = *(float*)(atk + 0x440);
            float mx = *(float*)(atk + 0x3EC);
            if (hp > 0.0f && mx > 0.0f && hp < mx)
            {
                float add = out * ls;
                if (add > 300.0f) add = 300.0f;             // 单次上限
                float v = hp + add;
                if (v > mx) v = mx;
                *(float*)(atk + 0x440) = v;
                float gain = v - hp;
                g_healTotal += gain;
                int side = *(int*)(atk + 0x438);
                if (side == 0) g_healAlly += gain;
                else           g_healEnemy += gain;
                ++g_healHits;
                if (gain >= 0.5f && g_healLogs < 300)
                {
                    ++g_healLogs;
                    Log("[lifesteal] side=%d %s +%.2f (dmg %.2f x %.0f%%) hp %.1f/%.1f",
                        side, nm, gain, out, ls * 100.0f, v, mx);
                }
            }
        }
    }
}

static void* g_atkTramp = nullptr;
static bool  g_atkHooked = false;

extern "C" void __cdecl C_NoteAttacker(DWORD p);

extern "C" __declspec(naked) void Hook_Attack()
{
    __asm
    {
        mov dword ptr [g_curAttacker], ecx
        pushad
        push ecx
        call C_NoteAttacker
        add  esp, 4
        popad
        jmp dword ptr [g_atkTramp]
    }
}

extern "C" void __cdecl C_NoteAttacker(DWORD p)
{
    NoteUnit(p);
}

// ---------------------------------------------------------------- 真刷怪（cLevel::Spawn）
static const DWORD SPAWN_ADDR = 0x4862A0;
static const int   SPAWN_LEN  = 6;     // push ebp; mov ebp,esp; and esp,-8
static void* g_spawnTramp = nullptr;
static bool  g_spawnHooked = false;
static volatile DWORD g_levelObj = 0;
static volatile DWORD g_spawnCalls = 0;
static volatile DWORD g_spawnArgName = 0, g_spawnArgFaction = 0, g_spawnArgLane = 0;

static volatile DWORD g_spawnLogCount = 0;
static void NoteSpawnName(const char* nm);
static void C_RecordSpawn(DWORD namePtr, DWORD faction, DWORD lane)
{
    ++g_spawnLogCount;
    if (g_spawnLogCount > 60) return;
    char shown[48] = "?";
    if (namePtr && ReadablePtr((void*)(namePtr + 8)))
    {
        DWORD buf = *(DWORD*)namePtr;          // cString +0 = 字符缓冲
        if (buf && ReadablePtr((void*)buf))
        {
            const char* c = (const char*)buf;
            int k = 0;
            for (; k < 40 && c[k] >= 32 && c[k] < 127; ++k) shown[k] = c[k];
            shown[k] = 0;
        }
    }
    NoteSpawnName(shown);
    static DWORD s_t0 = 0;
    DWORD now = GetTickCount();
    if (!s_t0) s_t0 = now;
    Log("[spawncall] t=%.2fs name='%s' f=%u l=%u",
        (now - s_t0) / 1000.0, shown, faction, lane);
}

extern "C" __declspec(naked) void Hook_Spawn()
{
    __asm
    {
        mov dword ptr [g_levelObj], ecx
        inc dword ptr [g_spawnCalls]
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  ebx, dword ptr [esp + 40]
        mov  ecx, dword ptr [esp + 44]
        push ecx
        push ebx
        push eax
        call C_RecordSpawn
        add  esp, 12
        popad
        mov eax, dword ptr [esp + 4]
        mov dword ptr [g_spawnArgName], eax
        mov eax, dword ptr [esp + 8]
        mov dword ptr [g_spawnArgFaction], eax
        mov eax, dword ptr [esp + 12]
        mov dword ptr [g_spawnArgLane], eax

        ; 出怪规则：命名/阵营/车道（可能改写全局缓存）
        pushad
        call C_ApplySpawnRules
        popad

        ; 写回参数槽
        mov eax, dword ptr [g_spawnArgName]
        mov dword ptr [esp + 4], eax
        mov eax, dword ptr [g_spawnArgFaction]
        mov dword ptr [esp + 8], eax
        mov eax, dword ptr [g_spawnArgLane]
        mov dword ptr [esp + 12], eax
        jmp dword ptr [g_spawnTramp]
    }
}

// ---------------------------------------------------------------- 出怪规则
// 配置文件 data\scripts\bug_spawn.vsc
//   每行一条规则，按顺序匹配：
//   map  <原单位> <新单位> [阵营|*]    把刷出的单位换成另一个
//   lane <车道0-3> <原单位|*>          强制车道
//   side <阵营0|1> <原单位|*>          强制阵营
struct SpawnRule
{
    int  kind;        // 0=map 1=lane 2=side
    char from[24];
    char to[24];      // 仅 map 用
    int  arg;         // lane/side 值
    int  sideFilter;  // -1 = 全部
};

#define MAX_SPAWN_RULE 64
static SpawnRule g_spawnRules[MAX_SPAWN_RULE];
static int       g_spawnRuleCount = 0;
static bool      g_spawnLogOn = true;
static volatile DWORD g_spawnApplied = 0;   // 命中规则的次数

// 名字 -> 游戏内 cString 指针缓存（复用游戏自己的字符串对象，避免崩溃）
struct NameCache { char name[24]; DWORD ptr; };
#define MAX_NAMECACHE 64
static NameCache g_nameCache[MAX_NAMECACHE];
static int       g_nameCacheCount = 0;

// 用游戏自己的 cString 构造函数造字符串对象（找不到现成的时候兜底）
typedef void(__cdecl* PFN_CSTRCTOR)(const char*);
static void MakeGameCString(const char* name)
{
    static char objs[24][16];
    static int  idx = 0;
    if (idx >= 24) return;
    char* obj = objs[idx];
    memset(obj, 0, 16);

    __asm
    {
        push esi
        push edi
        mov  esi, obj
        mov  eax, name
        push eax
        mov  eax, 0x4010E0
        call eax
        add  esp, 4
        pop  edi
        pop  esi
    }

    if (g_nameCacheCount < MAX_NAMECACHE)
    {
        strcpy_s(g_nameCache[g_nameCacheCount].name, name);
        g_nameCache[g_nameCacheCount].ptr = (DWORD)obj;
        ++g_nameCacheCount;
    }
    ++idx;
    Log("[spawn] made cString for '%s' at %p", name, obj);
}


static bool ReadNamePtr(DWORD namePtr, char* out, int cap)
{
    if (!namePtr || !ReadablePtr((void*)(namePtr + 8))) return false;
    DWORD buf = *(DWORD*)namePtr;
    if (!buf || !ReadablePtr((void*)buf)) return false;
    const char* c = (const char*)buf;
    int k = 0;
    for (; k < cap - 1 && c[k] >= 32 && c[k] < 127; ++k) out[k] = c[k];
    out[k] = 0;
    return k > 0;
}

// 在内存里找一个内容等于 name 的 cString 对象（游戏自己的）
static DWORD FindGameCString(const char* name)
{
    if (!name || !*name) return 0;
    for (int i = 0; i < g_nameCacheCount; ++i)
        if (strcmp(g_nameCache[i].name, name) == 0)
            return g_nameCache[i].ptr;

    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;
    int len = (int)strlen(name);

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY));
        if (ok && size <= 32u * 1024 * 1024)
        {
            for (BYTE* q = base; q + 0x10 < base + size; q += 4)
            {
                DWORD cand;
                memcpy(&cand, q, 4);
                if (cand < 0x10000 || cand > 0x7FFFFFFF) continue;
                if (!ReadablePtr((void*)(cand + len))) continue;
                if (memcmp((void*)cand, name, len) != 0) continue;
                if (((char*)cand)[len] != 0) continue;
                // cString 结构校验：+4 必须是长度，+8 必须是合理的引用计数字段
                int slen = 0;
                memcpy(&slen, q + 4, 4);
                if (slen != len) continue;
                int refc = 0;
                memcpy(&refc, q + 8, 4);
                if (refc < 0 || refc > 100000) continue;
                if (g_nameCacheCount < MAX_NAMECACHE)
                {
                    strcpy_s(g_nameCache[g_nameCacheCount].name, name);
                    g_nameCache[g_nameCacheCount].ptr = (DWORD)q;
                    ++g_nameCacheCount;
                }
                return (DWORD)q;
            }
        }
        addr = base + size;
    }
    // 内存里没有现成的字符串对象：放弃改名（自己构造会崩，不再尝试）
    static char warned[8][24];
    static int  warnCount = 0;
    for (int i = 0; i < warnCount; ++i)
        if (strcmp(warned[i], name) == 0) return 0;
    if (warnCount < 8)
    {
        strcpy_s(warned[warnCount], name);
        ++warnCount;
        Log("[spawn] target '%s' not found in memory, map skipped", name);
    }
    return 0;
}

static void LoadSpawnRules()
{
    g_spawnRuleCount = 0;
    char base[MAX_PATH], path[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(path, "%sdata\\scripts\\bug_spawn.vsc", base);

    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") != 0 || !f)
    {
        Log("[spawn] no bug_spawn.vsc");
        return;
    }
    char line[256];
    while (fgets(line, sizeof(line), f))
    {
        char* q = line;
        if ((unsigned char)q[0] == 0xEF) q += 3;
        while (*q == ' ' || *q == '\t') ++q;
        if (!*q || *q == '#' || *q == ';' || *q == '\r' || *q == '\n') continue;
        if (g_spawnRuleCount >= MAX_SPAWN_RULE) break;

        char op[16] = { 0 }, a[24] = { 0 }, b[24] = { 0 };
        int n = sscanf_s(q, "%15s %23s %23s", op, (unsigned)sizeof(op),
                         a, (unsigned)sizeof(a), b, (unsigned)sizeof(b));
        if (n < 2) continue;

        SpawnRule* r = &g_spawnRules[g_spawnRuleCount];
        memset(r, 0, sizeof(*r));
        r->sideFilter = -1;

        if (_stricmp(op, "map") == 0 && n >= 3)
        {
            r->kind = 0;
            strcpy_s(r->from, a);
            strcpy_s(r->to, b);
            char extra[8] = { 0 };
            if (sscanf_s(q, "%15s %23s %23s %7s", op, (unsigned)sizeof(op),
                         a, (unsigned)sizeof(a), b, (unsigned)sizeof(b),
                         extra, (unsigned)sizeof(extra)) >= 4 && extra[0] != '*')
                r->sideFilter = atoi(extra);
        }
        else if (_stricmp(op, "lane") == 0)
        {
            r->kind = 1;
            r->arg = atoi(a);
            strcpy_s(r->from, b[0] ? b : "*");
        }
        else if (_stricmp(op, "side") == 0)
        {
            r->kind = 2;
            r->arg = atoi(a);
            strcpy_s(r->from, b[0] ? b : "*");
        }
        else continue;

        ++g_spawnRuleCount;
    }
    fclose(f);
    Log("[spawn] loaded %d rules", g_spawnRuleCount);
    for (int i = 0; i < g_spawnRuleCount; ++i)
    {
        SpawnRule* r = &g_spawnRules[i];
        if (r->kind == 0)
            Log("[spawn]  map %s -> %s%s", r->from, r->to,
                r->sideFilter >= 0 ? (r->sideFilter ? " (敌)" : " (我)") : "");
        else if (r->kind == 1)
            Log("[spawn]  lane %d for %s", r->arg, r->from);
        else
            Log("[spawn]  side %d for %s", r->arg, r->from);
    }
}

static bool NameMatch(const char* ruleFrom, const char* name)
{
    return ruleFrom[0] == '*' || _stricmp(ruleFrom, name) == 0;
}

// 在 Spawn 之前调用：可改名 / 改阵营 / 改车道
extern "C" void __cdecl C_ApplySpawnRules()
{
    char name[24] = { 0 };
    if (!ReadNamePtr(g_spawnArgName, name, sizeof(name))) return;
    int faction = (int)g_spawnArgFaction;
    int lane = (int)g_spawnArgLane;

    for (int i = 0; i < g_spawnRuleCount; ++i)
    {
        SpawnRule* r = &g_spawnRules[i];
        if (r->kind == 0)
        {
            if (!NameMatch(r->from, name)) continue;
            if (r->sideFilter >= 0 && r->sideFilter != faction) continue;
            // 【安全开关】名字替换暂不执行：游戏按字符串对象指针缓存类型，
            // 借用别的 cString 会崩。改类型请用编辑器改关卡脚本（BugSetup / sendenemy）。
            static bool s_warned = false;
            if (!s_warned)
            {
                s_warned = true;
                Log("[spawn] map rules disabled (unstable); edit level scripts instead");
            }
            continue;
            DWORD p = FindGameCString(r->to);
            if (!p) continue;
            g_spawnArgName = p;
            if (g_spawnLogOn)
                Log("[spawn] map %s -> %s (f=%d l=%d)", name, r->to, faction, lane);
            ++g_spawnApplied;
            return;
        }
        if (r->kind == 1)
        {
            if (!NameMatch(r->from, name)) continue;
            g_spawnArgLane = (DWORD)r->arg;
            if (g_spawnLogOn)
                Log("[spawn] lane %s: %d -> %d", name, lane, r->arg);
            ++g_spawnApplied;
            return;
        }
        if (r->kind == 2)
        {
            if (!NameMatch(r->from, name)) continue;
            g_spawnArgFaction = (DWORD)r->arg;
            if (g_spawnLogOn)
                Log("[spawn] side %s: %d -> %d", name, faction, r->arg);
            ++g_spawnApplied;
            return;
        }
    }
}

// 本关出过的单位名（最多 24 个），用于反查是哪个关卡
static char g_seenBugs[24][24];
static int  g_seenBugCount = 0;

static void NoteSpawnName(const char* nm)
{
    if (!nm || !*nm) return;
    for (int i = 0; i < g_seenBugCount; ++i)
        if (strcmp(g_seenBugs[i], nm) == 0) return;
    if (g_seenBugCount >= 24) return;
    strcpy_s(g_seenBugs[g_seenBugCount], nm);
    ++g_seenBugCount;
}

// ---------------------------------------------------------------- 自动出怪开关
// 默认关闭；用控制台 autogen 1 打开，设置会写进 data\scripts\hook_cfg.txt
static bool g_autogen = false;

static void CfgPath(char* out, int cap)
{
    char base[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(out, cap, "%sdata\\scripts\\hook_cfg.txt", base);
}

static void LoadHookCfg()
{
    char path[MAX_PATH];
    CfgPath(path, MAX_PATH);
    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") != 0 || !f)
    {
        g_autogen = false;
        Log("[cfg] no hook_cfg.txt -> autogen OFF");
        return;
    }
    char line[128];
    while (fgets(line, sizeof(line), f))
    {
        char* q = line;
        if ((unsigned char)q[0] == 0xEF) q += 3;
        while (*q == ' ' || *q == '\t') ++q;
        if (_strnicmp(q, "autogen", 7) == 0)
        {
            char* eq = strchr(q, '=');
            if (eq) g_autogen = (atoi(eq + 1) != 0);
            else g_autogen = (atoi(q + 7) != 0);
        }
    }
    fclose(f);
    Log("[cfg] autogen=%d", (int)g_autogen);
}

static void SaveHookCfg()
{
    char path[MAX_PATH];
    CfgPath(path, MAX_PATH);
    FILE* f = nullptr;
    if (fopen_s(&f, path, "w") == 0 && f)
    {
        fprintf(f, "# BugBits Hook config\n");
        fprintf(f, "# autogen=1: write level-end marker for the auto-spawn tool\n");
        fprintf(f, "autogen=%d\n", g_autogen ? 1 : 0);
        fclose(f);
    }
}

static void SetAutogen(bool on)
{
    g_autogen = on;
    SaveHookCfg();
    Log("[cfg] autogen -> %d", (int)on);
}

static void** vtable(void* obj);
static bool PatchPointer(void** slot, void* newFn, void** oldFn);

// ---------------------------------------------------------------- 绘制调用探针
// D3D9 设备 vtable 中 DrawPrimitive / DrawIndexedPrimitive / DrawPrimitiveUP /
// DrawIndexedPrimitiveUP 是连续 4 个槽，先旁路挂上统计调用。
static DWORD g_drawArg1 = 0, g_drawArg2 = 0, g_drawArg3 = 0, g_drawArg4 = 0;
static DWORD g_drawCnt[4] = { 0, 0, 0, 0 };
static void* g_origDraw[4] = { nullptr, nullptr, nullptr, nullptr };

extern "C" void __cdecl C_ProbeDrawNoArg(int slot);

extern "C" void __cdecl C_ProbeDrawNoArg(int slot)
{
    ++g_drawCnt[slot];
    if (g_drawCnt[slot] <= 30)
        Log("[draw] slot%d cnt=%u a1=%08X a2=%08X a3=%08X a4=%08X",
            slot, g_drawCnt[slot], g_drawArg1, g_drawArg2, g_drawArg3, g_drawArg4);
}

extern "C" __declspec(naked) void Stub_Draw81()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_drawArg1], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_drawArg2], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_drawArg3], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_drawArg4], eax
        push 0
        call C_ProbeDrawNoArg
        add  esp, 4
        popad
        jmp  dword ptr [g_origDraw + 0 * 4]
    }
}

extern "C" __declspec(naked) void Stub_Draw82()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_drawArg1], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_drawArg2], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_drawArg3], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_drawArg4], eax
        push 1
        call C_ProbeDrawNoArg
        add  esp, 4
        popad
        jmp  dword ptr [g_origDraw + 1 * 4]
    }
}

extern "C" __declspec(naked) void Stub_Draw83()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_drawArg1], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_drawArg2], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_drawArg3], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_drawArg4], eax
        push 2
        call C_ProbeDrawNoArg
        add  esp, 4
        popad
        jmp  dword ptr [g_origDraw + 2 * 4]
    }
}

extern "C" __declspec(naked) void Stub_Draw84()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_drawArg1], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_drawArg2], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_drawArg3], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_drawArg4], eax
        push 3
        call C_ProbeDrawNoArg
        add  esp, 4
        popad
        jmp  dword ptr [g_origDraw + 3 * 4]
    }
}

static void InstallDrawProbe()
{
    if (!g_dev) return;
    void** vt = vtable(g_dev);
    void* stubs[4] = { (void*)Stub_Draw81, (void*)Stub_Draw82,
                       (void*)Stub_Draw83, (void*)Stub_Draw84 };
    for (int i = 0; i < 4; ++i)
    {
        int slot = 81 + i;
        if (vt[slot] == stubs[i]) continue;
        void* old = nullptr;
        if (PatchPointer(&vt[slot], stubs[i], &old))
        {
            g_origDraw[i] = old;
            Log("[draw] slot%d hooked orig=%p", slot, old);
        }
    }
}

// ---------------------------------------------------------------- 字体绘制探针
// 目的：抓出「文字」绘制时用的顶点 UV，判断引擎是按 gid 算格子还是读 vfm 表。
DWORD g_fontTexW = 0, g_fontTexH = 0;
static void* g_curTex = nullptr;
static volatile DWORD g_fontDraws = 0;

extern "C" void __cdecl C_LogFontDraw(DWORD pt, DWORD count, DWORD vptr, DWORD stride);

extern "C" void __cdecl C_LogFontDraw(DWORD pt, DWORD count, DWORD vptr, DWORD stride)
{
    if (g_fontTexW < 512) return;                  // 只看大纹理（字体图集）
    if (!vptr || !ReadablePtr((void*)vptr)) return;
    if (stride < 8 || stride > 128) return;
    if (g_fontDraws >= 6) return;
    ++g_fontDraws;

    Log("[font] draw tex=%ux%u pt=%u count=%u stride=%u ptr=%08X",
        g_fontTexW, g_fontTexH, pt, count, stride, vptr);

    DWORD n = count < 8 ? count : 8;
    for (DWORD i = 0; i < n; ++i)
    {
        DWORD base = vptr + i * stride;
        if (!ReadablePtr((void*)(base + stride - 1))) break;
        char line[256] = { 0 };
        DWORD words = stride / 4;
        if (words > 12) words = 12;
        for (DWORD w = 0; w < words; ++w)
        {
            int k = (int)strlen(line);
            DWORD v = *(DWORD*)(base + w * 4);
            float f = *(float*)&v;
            sprintf_s(line + k, sizeof(line) - k, "%08X(%.3f) ", v, f);
        }
        Log("[font]   v%u: %s", i, line);
    }
}

static void* g_fontOrigSetTex = nullptr;
static void* g_fontOrigDrawUP = nullptr;

typedef HRESULT (WINAPI *PFN_SETTEX)(IDirect3DDevice9*, DWORD, IDirect3DBaseTexture9*);

static HRESULT WINAPI Hook_FontSetTexture(IDirect3DDevice9* d, DWORD stage,
                                         IDirect3DBaseTexture9* tex)
{
    if (stage == 0)
    {
        g_curTex = tex;
        g_fontTexW = g_fontTexH = 0;
        if (tex)
        {
            IDirect3DTexture9* t2 = nullptr;
            if (SUCCEEDED(tex->QueryInterface(__uuidof(IDirect3DTexture9), (void**)&t2)) && t2)
            {
                D3DSURFACE_DESC desc;
                if (SUCCEEDED(t2->GetLevelDesc(0, &desc)))
                {
                    g_fontTexW = desc.Width;
                    g_fontTexH = desc.Height;
                }
                t2->Release();
            }
        }
    }
    PFN_SETTEX fn = (PFN_SETTEX)g_fontOrigSetTex;
    return fn ? fn(d, stage, tex) : E_FAIL;
}

extern "C" __declspec(naked) void Hook_FontDrawUP()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        push eax
        mov  eax, dword ptr [esp + 44]
        push eax
        mov  eax, dword ptr [esp + 52]
        push eax
        mov  eax, dword ptr [esp + 60]
        push eax
        call C_LogFontDraw
        add  esp, 16
        popad
        jmp  dword ptr [g_fontOrigDrawUP]
    }
}

static void InstallFontProbe()
{
    if (!g_dev || g_fontOrigDrawUP) return;
    void** vt = vtable(g_dev);
    if (!g_fontOrigSetTex) PatchPointer(&vt[65], (void*)Hook_FontSetTexture, &g_fontOrigSetTex);
    if (!g_fontOrigDrawUP) PatchPointer(&vt[88], (void*)Hook_FontDrawUP, &g_fontOrigDrawUP);
    Log("[font] probe installed settx=%p drawup=%p", g_fontOrigSetTex, g_fontOrigDrawUP);
}

extern DWORD g_fontTexW, g_fontTexH;
// ---------------------------------------------------------------- 绘制槽位全探针
#define DRAW_SLOTS 10
static DWORD g_slotCnt[DRAW_SLOTS];
static DWORD g_slotArg[DRAW_SLOTS][8];
static void* g_slotOrig[DRAW_SLOTS];

extern "C" void __cdecl C_OnDrawSlot(int idx);

extern "C" void __cdecl C_OnDrawSlot(int idx)
{
    return;   // 探针默认关闭
    if (g_fontTexW < 1024) return;
    if (idx < 0 || idx >= DRAW_SLOTS) return;
    DWORD n = ++g_slotCnt[idx];
    if (n > 2000) return;
    if (!((n <= 30) || ((n % 200) == 0))) return;

    Log("[ds] slot%d n=%u a1=%u a2=%u a3=%08X a4=%u a5=%08X a6=%u",
        80 + idx, n, g_slotArg[idx][0], g_slotArg[idx][1], g_slotArg[idx][2],
        g_slotArg[idx][3], g_slotArg[idx][4], g_slotArg[idx][5]);

    for (int a = 1; a < 6; ++a)          // 跳过第 1 个参数（通常是 this/设备指针）
    {
        DWORD p = g_slotArg[idx][a];
        if (p < 0x10000 || !ReadablePtr((void*)p)) continue;
        if (p == (DWORD)g_dev) continue;
        if (!ReadablePtr((void*)(p + 40))) continue;
        char buf[256] = { 0 };
        for (int i = 0; i < 10; ++i)
        {
            int k = (int)strlen(buf);
            sprintf_s(buf + k, sizeof(buf) - k, "%08X ", *(DWORD*)(p + i * 4));
        }
        Log("[ds]   a%d@%08X: %s", a + 1, p, buf);
        break;
    }
}

extern "C" __declspec(naked) void StubDrawSlot80()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 0], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 4], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 8], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 12], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 16], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 20], eax
        push 0
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 0]
    }
}

extern "C" __declspec(naked) void StubDrawSlot81()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 32], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 36], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 40], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 44], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 48], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 52], eax
        push 1
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 4]
    }
}

extern "C" __declspec(naked) void StubDrawSlot82()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 64], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 68], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 72], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 76], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 80], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 84], eax
        push 2
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 8]
    }
}

extern "C" __declspec(naked) void StubDrawSlot83()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 96], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 100], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 104], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 108], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 112], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 116], eax
        push 3
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 12]
    }
}

extern "C" __declspec(naked) void StubDrawSlot84()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 128], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 132], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 136], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 140], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 144], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 148], eax
        push 4
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 16]
    }
}

extern "C" __declspec(naked) void StubDrawSlot85()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 160], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 164], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 168], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 172], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 176], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 180], eax
        push 5
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 20]
    }
}

extern "C" __declspec(naked) void StubDrawSlot86()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 192], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 196], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 200], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 204], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 208], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 212], eax
        push 6
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 24]
    }
}

extern "C" __declspec(naked) void StubDrawSlot87()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 224], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 228], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 232], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 236], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 240], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 244], eax
        push 7
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 28]
    }
}

extern "C" __declspec(naked) void StubDrawSlot88()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 256], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 260], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 264], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 268], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 272], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 276], eax
        push 8
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 32]
    }
}

extern "C" __declspec(naked) void StubDrawSlot89()
{
    __asm
    {
        pushad
        mov  eax, dword ptr [esp + 36]
        mov  dword ptr [g_slotArg + 288], eax
        mov  eax, dword ptr [esp + 40]
        mov  dword ptr [g_slotArg + 292], eax
        mov  eax, dword ptr [esp + 44]
        mov  dword ptr [g_slotArg + 296], eax
        mov  eax, dword ptr [esp + 48]
        mov  dword ptr [g_slotArg + 300], eax
        mov  eax, dword ptr [esp + 52]
        mov  dword ptr [g_slotArg + 304], eax
        mov  eax, dword ptr [esp + 56]
        mov  dword ptr [g_slotArg + 308], eax
        push 9
        call C_OnDrawSlot
        add  esp, 4
        popad
        jmp  dword ptr [g_slotOrig + 36]
    }
}

static void InstallDrawSlotProbe()
{
    if (!g_dev) return;
    void** vt = vtable(g_dev);
    void* stubs[DRAW_SLOTS] = {
        (void*)StubDrawSlot80,
        (void*)StubDrawSlot81,
        (void*)StubDrawSlot82,
        (void*)StubDrawSlot83,
        (void*)StubDrawSlot84,
        (void*)StubDrawSlot85,
        (void*)StubDrawSlot86,
        (void*)StubDrawSlot87,
        (void*)StubDrawSlot88,
        (void*)StubDrawSlot89,
    };
    for (int i = 0; i < DRAW_SLOTS; ++i)
    {
        if (g_slotOrig[i]) continue;
        int slot = 80 + i;
        void* old = nullptr;
        if (PatchPointer(&vt[slot], stubs[i], &old)) g_slotOrig[i] = old;
    }
    Log("[ds] probe installed slots 80..89", 80, 89);
}

// ---------------------------------------------------------------- 毒雾粒子探针
// 0x4AF9D0: push 0x004E0B04  ("Particles/blob_01")  5 字节
// 在这里挂日志钩子，记录调用者地址，用于区分毒虫/新单位的雾粒子来源
static void* g_blobTramp = nullptr;
static volatile DWORD g_blobCount = 0;

extern "C" void __cdecl C_LogBlobCaller(DWORD ret);

extern "C" __declspec(naked) void Hook_BlobParticle()
{
    __asm
    {
        pushad
        push ebp
        call C_LogBlobCaller
        add  esp, 4
        popad
        jmp  dword ptr [g_blobTramp]
    }
}

extern "C" void __cdecl C_LogBlobCaller(DWORD ebpVal)
{
    ++g_blobCount;
    if (g_blobCount > 1) return;   // 只记前几个，避免刷日志

    DWORD em = 0;
    if (ebpVal && ReadablePtr((void*)(ebpVal + 0x5ac)))
        em = *(DWORD*)(ebpVal + 0x5ac);

    Log("[blob] #%u ebp=%08X emitter=%08X", g_blobCount, ebpVal, em);
    if (em && ReadablePtr((void*)(em + 0x140)))
    {
        for (int block = 0; block < 0x140; block += 0x40)
        {
            char line[512] = { 0 };
            for (int i = 0; i < 16; ++i)
            {
                int n = (int)strlen(line);
                sprintf_s(line + n, sizeof(line) - n, "%08X ", *(DWORD*)(em + block + i * 4));
            }
            Log("[blob]   +%03X: %s", block, line);
        }
    }
}

static void InstallBlobProbe()
{
    if (g_blobTramp) return;
    InstallInlineHook(0x4AF9D0, 5, (void*)Hook_BlobParticle, &g_blobTramp);
    Log("[blob] probe installed tramp=%p", g_blobTramp);
}

// ---------------------------------------------------------------- 远程攻击专属分支
// 0x4ACB33: mov ecx,"toxicbug" / mov eax,esi / call 0x401780 / test al,al / jne 0x4ACE11
// 共 20 字节，只对 toxicbug / toxichero / toxichero_tick 生效。
// 这里改成调用我们的判断，把 Stoxicbu 也加进去，其余逻辑保持不变。
static volatile DWORD g_specialHits = 0;
static DWORD g_addrNameCmp = 0x401780;
static DWORD g_addrSpecial = 0x4ACE11;

static bool ReadAnyName(DWORD p, char* out, int cap)
{
    out[0] = 0;
    if (!p || !ReadablePtr((void*)p)) return false;
    const char* c = (const char*)p;
    bool printable = true;
    for (int i = 0; i < 24 && c[i]; ++i)
        if (c[i] < 32 || c[i] > 126) { printable = false; break; }
    if (!printable)
    {
        DWORD buf = *(DWORD*)p;          // 可能是 cString 对象
        if (!buf || !ReadablePtr((void*)buf)) return false;
        c = (const char*)buf;
    }
    int k = 0;
    for (; k < cap - 1 && c[k] >= 32 && c[k] < 127; ++k) out[k] = c[k];
    out[k] = 0;
    return k > 0;
}

extern "C" int __cdecl C_CheckSpecialName(DWORD p)
{
    char nm[32];
    if (!ReadAnyName(p, nm, sizeof(nm))) return 0;
    if (_stricmp(nm, "toxicbug") == 0 ||
        _stricmp(nm, "toxichero") == 0 ||
        _stricmp(nm, "toxichero_tick") == 0 ||
        _stricmp(nm, "Stoxicbu") == 0)
    {
        ++g_specialHits;
        return 1;
    }
    return 0;
}

extern "C" __declspec(naked) void Stub_SpecialCheck()
{
    __asm
    {
        pushad
        push esi
        call C_CheckSpecialName
        add  esp, 4
        test eax, eax
        popad
        jnz  isSpecial

        ; 原来对 toxicbug 的那次比较，照旧执行
        mov  ecx, 0x4E1130
        mov  eax, esi
        mov  edx, dword ptr [g_addrNameCmp]
        call edx
        test al, al
        jnz  isSpecial
        ret

    isSpecial:
        add  esp, 4                      ; 丢掉 call 压入的返回地址，保持栈平衡
        mov  edx, dword ptr [g_addrSpecial]
        jmp  edx
    }
}

static void InstallSpecialRangedHook()
{
    BYTE* p = (BYTE*)0x4ACB33;
    DWORD old = 0;
    if (!VirtualProtect(p, 20, PAGE_EXECUTE_READWRITE, &old))
    {
        Log("[ranged] VirtualProtect failed");
        return;
    }
    DWORD rel = (DWORD)Stub_SpecialCheck - (0x4ACB33 + 5);
    p[0] = 0xE8;                       // call
    memcpy(p + 1, &rel, 4);
    memset(p + 5, 0x90, 15);           // 其余用 nop 填满
    DWORD tmp = 0;
    VirtualProtect(p, 20, old, &tmp);
    FlushInstructionCache(GetCurrentProcess(), p, 20);
    Log("[ranged] special-name hook installed (toxicbug/toxichero/Stoxicbu)");
}

// ---------------------------------------------------------------- 结算界面钩子
// 游戏显示结算界面时会 push "GUI_WON" / "GUI_LOST" 字符串（各 5 字节指令）
//   0x46CF02  push 0x004DB738  (GUI_WON)
//   0x46CD55  push 0x004DB700  (GUI_LOST)
// 直接在这两条指令上挂 5 字节内联钩子，比猜 vtable 可靠得多。
static void* g_winTramp = nullptr;
static void* g_loseTramp = nullptr;
static volatile LONG g_endWin = 0;
static volatile LONG g_endByProfile = 0;
static volatile LONG g_endLose = 0;

extern "C" __declspec(naked) void Hook_LevelWin()
{
    __asm
    {
        mov dword ptr [g_endWin], 1
        jmp dword ptr [g_winTramp]
    }
}

extern "C" __declspec(naked) void Hook_LevelLose()
{
    __asm
    {
        mov dword ptr [g_endLose], 1
        jmp dword ptr [g_loseTramp]
    }
}

static void InstallLevelEndHooks()
{
    if (!g_winTramp)
        InstallInlineHook(0x46CF02, 5, (void*)Hook_LevelWin, &g_winTramp);
    if (!g_loseTramp)
        InstallInlineHook(0x46CD55, 5, (void*)Hook_LevelLose, &g_loseTramp);
    Log("[levelend] win hook=%p lose hook=%p", g_winTramp, g_loseTramp);
}

// ---------------------------------------------------------------- 关卡结束检测
// cLevel 对象 vtable 固定为 0x4E203C（实测）。对象被销毁或换关时 vtable 会变，
// 以此判定「本关结束」。
static const DWORD LEVEL_VTABLE = 0x004E203C;
static DWORD g_lvSeen = 0;              // 上次确认有效的关卡对象
static char  g_lvId[64] = { 0 };        // 关卡名（LEVELNAME_xxx）
static char  g_lvFile[64] = { 0 };      // 关卡文件名（challenge_01）
static bool  g_lvActive = false;

// 在关卡对象里找 LEVELNAME_ 开头的字符串，得到关卡 id
static void FindLevelId(DWORD lv)
{
    g_lvId[0] = 0;
    g_lvFile[0] = 0;
    if (!lv || !ReadablePtr((void*)lv)) return;

    // 1) 先按 cString 指针找
    for (int off = 0; off < 0x4000; off += 4)
    {
        DWORD slot = lv + off;
        if (!ReadablePtr((void*)slot)) break;
        DWORD buf = *(DWORD*)slot;
        if (!buf || buf < 0x10000 || !ReadablePtr((void*)buf)) continue;
        const char* c = (const char*)buf;
        if (strncmp(c, "LEVELNAME_", 10) != 0) continue;
        int k = 0;
        for (; k < 40 && c[k] >= 32 && c[k] < 127; ++k) g_lvId[k] = c[k];
        g_lvId[k] = 0;
        Log("[levelend] level id = %s (cString)", g_lvId);
        return;
    }

    // 2) 再按原始字节在对象附近扫（属性可能内联存储）
    const char* pat = "LEVELNAME_";
    for (int off = -0x4000; off < 0x40000; off += 1)
    {
        BYTE* q = (BYTE*)lv + off;
        if (!ReadablePtr(q) || !ReadablePtr(q + 40)) continue;
        if (memcmp(q, pat, 10) != 0) continue;
        int k = 0;
        for (; k < 40 && q[k] >= 32 && q[k] < 127; ++k) g_lvId[k] = (char)q[k];
        g_lvId[k] = 0;
        Log("[levelend] level id = %s (raw @%08X)", g_lvId, (DWORD)q);
        return;
    }
    Log("[levelend] level id not found");
}

// 用关卡 id 反查关卡文件名（扫 data\scripts\levels\*.vsc 里的 NameText）
static void FindLevelFile()
{
    g_lvFile[0] = 0;
    if (!g_lvId[0]) return;

    char base[MAX_PATH], dir[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(dir, "%sdata\\scripts\\levels", base);

    WIN32_FIND_DATAA fd;
    char mask[MAX_PATH];
    sprintf_s(mask, "%s\\*.vsc", dir);
    HANDLE h = FindFirstFileA(mask, &fd);
    if (h == INVALID_HANDLE_VALUE) return;

    do
    {
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) continue;
        char path[MAX_PATH];
        sprintf_s(path, "%s\\%s", dir, fd.cFileName);
        FILE* f = nullptr;
        if (fopen_s(&f, path, "rb") != 0 || !f) continue;
        char buf[8192];
        size_t n = fread(buf, 1, sizeof(buf) - 1, f);
        fclose(f);
        buf[n] = 0;
        char needle[96];
        sprintf_s(needle, "NameText %s", g_lvId);
        if (strstr(buf, needle))
        {
            strncpy_s(g_lvFile, fd.cFileName, _TRUNCATE);
            Log("[levelend] level file = %s", g_lvFile);
            break;
        }
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}

static void WriteMarker(const char* tag)
{
    char base[MAX_PATH], path[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(path, "%sdata\\scripts\\_levelend.txt", base);
    FILE* f = nullptr;
    if (fopen_s(&f, path, "w") == 0 && f)
    {
        fprintf(f, "%s\n%s\n%s\n%lu\n", tag, g_lvId, g_lvFile,
                (unsigned long)GetTickCount());
        for (int i = 0; i < g_seenBugCount; ++i)
            fprintf(f, "%s\n", g_seenBugs[i]);
        fclose(f);
    }
    Log("[levelend] marker written: %s id=%s file=%s", tag, g_lvId, g_lvFile);
}

static void LevelEndCheck()
{
    if (!g_autogen) return;      // 默认关闭：不写任何标记
    static DWORD last = 0;
    DWORD now = GetTickCount();
    if (now - last < 400) return;
    last = now;

    // 结算界面钩子（最可靠）
    if (g_endWin || g_endLose)
    {
        g_endWin = 0;
        g_endLose = 0;
        g_lvActive = false;
        WriteMarker("end");
        g_seenBugCount = 0;
        Log("[levelend] results screen detected -> end marker");
        return;
    }

    // 档案被写回（回主菜单 / 换档案）也视为本关结束
    if (g_endByProfile)
    {
        g_endByProfile = 0;
        if (g_lvActive)
        {
            g_lvActive = false;
            WriteMarker("end");
            g_seenBugCount = 0;
            Log("[levelend] profile saved -> end marker");
        }
        return;
    }

    DWORD lv = g_levelObj;
    if (!lv)
    {
        return;
    }
    if (!ReadablePtr((void*)lv))
    {
        if (g_lvActive)
        {
            g_lvActive = false;
            WriteMarker("end");
        }
        return;
    }
    DWORD vt = *(DWORD*)lv;
    if (vt == LEVEL_VTABLE)
    {
        if (!g_lvActive)
        {
            g_lvActive = true;
            g_lvSeen = lv;
            g_seenBugCount = 0;
            FindLevelId(lv);
            FindLevelFile();
            Log("[levelend] level start (id=%s file=%s, seen=%d)",
                g_lvId, g_lvFile, g_seenBugCount);
        }
        return;
    }
    // vtable 变了：说明关卡对象被换掉 / 销毁
    if (g_lvActive)
    {
        g_lvActive = false;
        WriteMarker("end");
        Log("[levelend] level ended (vtable %08X -> %08X)", LEVEL_VTABLE, vt);
    }
}

// ---------------------------------------------------------------- 车道诊断
static const DWORD LOOKUP_LANE_ADDR = 0x484A40;

// LookupLane：EAX = level，栈参数 (faction, lane)，callee 清理 8 字节
static DWORD CallLookupLane(DWORD level, int faction, int lane)
{
    DWORD result = 0;
    __asm
    {
        push lane
        push faction
        mov  eax, dword ptr [level]
        call dword ptr [LOOKUP_LANE_ADDR]
        mov  dword ptr [result], eax
    }
    return result;
}

static void CmdLanes()
{
    if (!g_levelObj) { ConPrint("lanes: level not captured yet"); return; }
    ConPrint("level=%08X", g_levelObj);
    for (int f = 0; f <= 1; ++f)
    {
        for (int l = 0; l <= 3; ++l)
        {
            DWORD obj = CallLookupLane(g_levelObj, f, l);
            if (obj)
                ConPrint("  faction %d lane %d -> %08X", f, l, obj);
        }
    }
}

// ---------------------------------------------------------------- 花蜜探测
// level+0x22C = 玩家0 对象，level+0x230 = 玩家1 对象
static volatile DWORD g_nectarAddr = 0;    // 找到后记录

// ---------------------------------------------------------------- 花蜜地址
static DWORD g_nectarHolder = 0x000AFC20;   // 存放"指向花蜜值的指针"的位置
static DWORD g_nectarValueAddr = 0x18D9D3FC; // 已知的花蜜值地址（上一关实测）

// 优先走指针链，失败则退回固定地址；返回 0 表示不可用
static float ReadNectar(DWORD* usedAddr)
{
    if (usedAddr) *usedAddr = 0;

    if (ReadablePtr((void*)g_nectarHolder))
    {
        DWORD p = *(DWORD*)g_nectarHolder;
        if (p && ReadablePtr((void*)p))
        {
            float v = *(float*)p;
            if (v >= 0.0f && v <= 100000.0f)
            {
                if (usedAddr) *usedAddr = p;
                return v;
            }
        }
    }
    if (ReadablePtr((void*)g_nectarValueAddr))
    {
        float v = *(float*)g_nectarValueAddr;
        if (v >= 0.0f && v <= 100000.0f)
        {
            if (usedAddr) *usedAddr = g_nectarValueAddr;
            return v;
        }
    }
    return -1.0f;
}

// ---------------------------------------------------------------- 接口对象探测
static const DWORD GIFACE_PTR_ADDR = 0x54398C;

// ---------------------------------------------------------------- 定向数值查找
static void ScanObjForValue(const char* tag, DWORD obj, int size, float want)
{
    if (!obj || !ReadablePtr((void*)obj)) { ConPrint("%s: 无效", tag); return; }
    int hits = 0;
    for (int off = 0; off < size; off += 4)
    {
        DWORD raw = Rd(obj, off, 0);
        float v = *(float*)&raw;
        if (!(v >= -1e9f && v <= 1e9f)) continue;        // 过滤 NaN/Inf
        float d = v - want;
        if (d < 0.0f) d = -d;
        if (d > 0.01f) continue;
        ConPrint("  %s +%03X = %.1f", tag, off, v);
        if (++hits >= 8) break;
    }
    if (!hits) ConPrint("  %s: 无命中", tag);
}

// ---------------------------------------------------------------- 花蜜自动侦察
#define NSNAP_MAX 30000
static DWORD g_nsAddr[NSNAP_MAX];
static float g_nsVal[NSNAP_MAX];
static int   g_nsCount = 0;

static bool PlausibleNectar(float v)
{
    if (!(v >= 0.5f && v <= 9999.0f)) return false;
    float r = (float)(int)(v + 0.5f);
    float d = v - r;
    if (d < 0.0f) d = -d;
    return d <= 0.001f;
}

// ---------------------------------------------------------------- 花蜜绑定
static DWORD g_nectarBound = 0;
static float g_nSpent = 0.0f;
static float g_nBase = -1.0f;
static int   g_nbondPhase = 0;

static void NectarSave()
{
    char path[MAX_PATH], base[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(path, "%sdata\\scripts\\nectar_addr.txt", base);
    FILE* f = nullptr;
    if (fopen_s(&f, path, "w") == 0 && f)
    {
        fprintf(f, "%08X\n", g_nectarBound);
        fclose(f);
    }
}

static void NectarLoad()
{
    char path[MAX_PATH], base[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(path, "%sdata\\scripts\\nectar_addr.txt", base);
    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") == 0 && f)
    {
        unsigned int a = 0;
        if (fscanf_s(f, "%x", &a) == 1) g_nectarBound = a;
        fclose(f);
    }
}

// ---------------------------------------------------------------- 自动路径
static DWORD g_nectarHolder2 = 0x000AFC28;   // 存着属性数组对象指针
#define NEC_VTABLE 0x004E2B14

static DWORD NectarAuto()
{
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;
    DWORD best = 0;
    int hits = 0;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY));

        if (ok)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                if (*(DWORD*)q != NEC_VTABLE) continue;
                DWORD obj = (DWORD)q;
                if (!ReadablePtr((void*)(obj + 0x30))) continue;

                DWORD elemSize = *(DWORD*)(obj + 0x2C);
                DWORD count = *(DWORD*)(obj + 0x24);
                DWORD cap = *(DWORD*)(obj + 0x28);
                DWORD data = *(DWORD*)(obj + 0x30);
                if (!data || !ReadablePtr((void*)data)) continue;
                if (count < 1 || count > 64) continue;
                if (cap < count * elemSize) continue;

                float v = *(float*)data;
                if (!(v >= 0.0f && v <= 99999.0f)) continue;

                ++hits;
                Log("[nectar] hit obj=%08X data=%08X val=%.1f elem=%u count=%u cap=%u",
                    obj, data, v, elemSize, count, cap);
                if (v > 0.0f && !best) best = data;
            }
        }
        addr = base + size;
    }
    Log("[nectar] scan done, hits=%d best=%08X", hits, best);
    return best;
}

static void CmdNPath()
{
    if (!ReadablePtr((void*)g_nectarHolder2)) { ConPrint("npath: holder bad"); return; }
    DWORD obj = *(DWORD*)g_nectarHolder2;
    ConPrint("holder %08X -> obj %08X", g_nectarHolder2, obj);
    if (!obj || !ReadablePtr((void*)obj)) return;
    ConPrint("  vtable=%08X (expect %08X)", *(DWORD*)obj, NEC_VTABLE);
    ConPrint("  count=%u cap=%u elemSize=%u",
             *(DWORD*)(obj + 0x24), *(DWORD*)(obj + 0x28), *(DWORD*)(obj + 0x2C));
    DWORD data = *(DWORD*)(obj + 0x30);
    ConPrint("  data=%08X", data);
    if (data && ReadablePtr((void*)data))
        ConPrint("  nectar=%.1f", *(float*)data);
}

static float NectarNow()
{
    if (g_trapActive) return -1.0f;

    // 地址失效或读到 0 时，尝试自动定位（2 秒限流）
    bool needAuto = !g_nectarBound || !ReadablePtr((void*)g_nectarBound);
    if (!needAuto && *(float*)g_nectarBound == 0.0f) needAuto = true;

    // 自动扫描已禁用（虚表太通用，9172 个匹配，且会卡住游戏）
    if (!g_nectarBound || !ReadablePtr((void*)g_nectarBound)) return -1.0f;
    float v = *(float*)g_nectarBound;
    if (!(v >= 0.0f && v <= 99999.0f)) return -1.0f;
    return v;
}

static void NectarTarget(float* out)
{
    float t = g_nBase - g_nSpent;
    if (t < 0.0f) t = 0.0f;
    *out = t;
}

// 每帧调用：游戏把值同步回真值后，再按已花扣回去
static void NectarTick()
{
    if (g_trapActive) return;
    if (!g_nectarBound || !ReadablePtr((void*)g_nectarBound)) return;
    float cur = *(float*)g_nectarBound;
    if (!(cur >= 0.0f && cur <= 99999.0f)) return;

    if (g_nBase < 0.0f) { g_nBase = cur; g_nSpent = 0.0f; return; }

    float target = g_nBase - g_nSpent;
    if (target < 0.0f) target = 0.0f;

    float diff = cur - target;
    if (diff < 0.0f) diff = -diff;

    if (diff > 0.5f)
    {
        if (cur > target) g_nBase = cur;      // 游戏给自己加/减了花蜜
        float t2 = g_nBase - g_nSpent;
        if (t2 < 0.0f) t2 = 0.0f;
        *(float*)g_nectarBound = t2;
    }
}

static void NectarSpend(float cost)
{
    if (!g_nectarBound || !ReadablePtr((void*)g_nectarBound)) return;
    g_nSpent += cost;
    float t;
    NectarTarget(&t);
    *(float*)g_nectarBound = t;
}

// ---------------------------------------------------------------- 写入验证
// ---------------------------------------------------------------- 写入陷阱
static DWORD g_trapPage = 0;
static DWORD g_trapOldProt = 0;
static volatile LONG g_trapHit = 0;
static DWORD g_trapEip = 0;
static DWORD g_trapFaultAddr = 0;
static DWORD g_trapEax = 0;
static DWORD g_trapEbp = 0;
static DWORD g_trapEsi = 0;
static DWORD g_trapEsp = 0;
static DWORD g_trapStack[8];
static BYTE  g_trapBytes[16];
static void* g_trapHandler = nullptr;

static LONG CALLBACK TrapHandler(EXCEPTION_POINTERS* ep)
{
    if (!g_trapActive) return EXCEPTION_CONTINUE_SEARCH;
    if (ep->ExceptionRecord->ExceptionCode != EXCEPTION_ACCESS_VIOLATION)
        return EXCEPTION_CONTINUE_SEARCH;

    ULONG_PTR fault = ep->ExceptionRecord->ExceptionInformation[1];
    if ((DWORD)fault < g_trapPage || (DWORD)fault >= g_trapPage + 0x1000)
        return EXCEPTION_CONTINUE_SEARCH;

    CONTEXT* ctx = ep->ContextRecord;
    DWORD eip = ctx->Eip;

    // 只关心游戏模块里的写入
    if (eip >= 0x400000 && eip < 0x8D4000)
    {
        g_trapEip = eip;
        g_trapFaultAddr = (DWORD)fault;
        g_trapEax = ctx->Eax;
        g_trapEbp = ctx->Ebp;
        g_trapEsi = ctx->Esi;
        g_trapEsp = ctx->Esp;
        for (int i = 0; i < 8; ++i)
        {
            DWORD a = ctx->Esp + i * 4;
            g_trapStack[i] = ReadablePtr((void*)a) ? *(DWORD*)a : 0;
        }
        memcpy(g_trapBytes, (const void*)eip, 16);
        g_trapHit = 1;
    }

    // 恢复保护，让写入继续
    DWORD tmp = 0;
    VirtualProtect((void*)g_trapPage, 0x1000, g_trapOldProt, &tmp);
    g_trapActive = 0;
    return EXCEPTION_CONTINUE_EXECUTION;
}

static void TrapInstall()
{
    if (!g_trapHandler)
        g_trapHandler = AddVectoredExceptionHandler(1, TrapHandler);
}

// ---------------------------------------------------------------- 花蜜写入钩子
// 0x44BA60: cArray<T>::Set(index, value)，this 在 ESI
// 入口栈: [esp]=返回地址 [esp+4]=index [esp+8]=value(float)
#define ARRSET_ADDR 0x44BA60
static bool   g_arrSetHooked = false;
static void*  g_arrSetTramp = nullptr;
static int    g_nectarIndex = 24;
static volatile LONG g_arrLogOn = 0;
static int    g_arrLogCount = 0;

extern "C" void __cdecl OnArraySet(DWORD index, DWORD valueBits, DWORD caller, DWORD thisPtr)
{
    if (!g_arrLogOn || g_arrLogCount > 400) return;
    if (index > 400) return;

    float v = *(float*)&valueBits;
    if (!(v >= 0.5f && v <= 9999.0f)) return;
    float r = (float)(int)(v + 0.5f);
    float d = v - r;
    if (d < 0.0f) d = -d;
    if (d > 0.01f) return;

    Log("[nwrite] idx=%d val=%.1f caller=%08X obj=%08X", (int)index, v, caller, thisPtr);
    if (g_arrLogCount < 60) ConPrint("[nwrite] idx=%d %.1f by %08X", (int)index, v, caller);
    ++g_arrLogCount;
}

static void __declspec(naked) Hook_ArraySet()
{
    __asm
    {
        pushfd
        pushad
        mov  eax, [esp + 36 + 4]     // index
        mov  ecx, [esp + 36 + 8]     // value bits
        mov  edx, [esp + 36 + 0]     // caller (返回地址)
        push esi                     // this
        push edx
        push ecx
        push eax
        call OnArraySet
        add  esp, 16
        popad
        popfd
        jmp  dword ptr [g_arrSetTramp]
    }
}

// ---------------------------------------------------------------- 反推数组对象
// ---------------------------------------------------------------- 真花蜜对象
#define NECTAR_VT 0x004E1E04
static DWORD g_nectarIntAddr = 0;

// ---------------------------------------------------------------- 定向 int 搜索
static void ScanForIntAt184(int want)
{
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;
    int hits = 0;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY));

        if (ok)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                if (*(int*)q != want) continue;
                DWORD obj = (DWORD)q - 0x184;
                if (!ReadablePtr((void*)obj)) continue;
                DWORD vt = *(DWORD*)obj;
                if (vt < 0x4C0000 || vt > 0x500000) continue;   // 必须是 .rdata 里的虚表
                ConPrint("  obj=%08X vtable=%08X  +184=%d", obj, vt, want);
                if (++hits >= 10) break;
            }
        }
        addr = base + size;
        if (hits >= 10) break;
    }
    if (!hits) ConPrint("  no match for %d at +0x184", want);
}

static void CmdNVt()
{
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;
    int hits = 0;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY));

        if (ok)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                if (*(DWORD*)q != NECTAR_VT) continue;
                DWORD obj = (DWORD)q;
                if (!ReadablePtr((void*)(obj + 0x200))) continue;

                int nv = *(int*)(obj + 0x184);
                int cnt = *(int*)(obj + 0x194);
                ConPrint("  obj=%08X nectar(int)=%d +0x194=%d", obj, nv, cnt);
                if (nv >= 0 && nv <= 99999 && !g_nectarIntAddr)
                    g_nectarIntAddr = obj + 0x184;
                if (++hits >= 8) break;
            }
        }
        addr = base + size;
        if (hits >= 8) break;
    }
    if (!hits) ConPrint("  no object with vtable %08X", NECTAR_VT);
    else ConPrint("  -> nectar int @ %08X", g_nectarIntAddr);

    if (g_nectarIntAddr && ReadablePtr((void*)g_nectarIntAddr))
    {
        int v = *(int*)g_nectarIntAddr;
        ConPrint("  value = %d (只读检查)", v);
    }
}

static void CmdNIndex()
{
    if (!g_nectarBound || !ReadablePtr((void*)g_nectarBound))
    {
        ConPrint("nindex: bind nectar first (nbond)");
        return;
    }
    DWORD a = g_nectarBound;
    ConPrint("nindex: nectar @ %08X = %.0f", a, *(float*)a);

    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;
    int found = 0;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY)) &&
                  size <= 16u * 1024 * 1024;

        if (ok)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                DWORD v = *(DWORD*)q;
                if (v > a || v + 256 < a) continue;
                DWORD diff = a - v;
                if (diff % 4) continue;
                DWORD idx = diff / 4;
                if (idx > 64) continue;

                ConPrint("  HIT q=%08X idx=%u", (DWORD)q, idx);
                for (int k = 8; k >= 1; --k)
                {
                    DWORD o = (DWORD)q - k * 4;
                    if (!ReadablePtr((void*)o)) continue;
                    ConPrint("    -%02X: %08X", k * 4, *(DWORD*)o);
                }
                if (++found >= 4) break;
            }
        }
        addr = base + size;
        if (found >= 6) break;
    }
    if (!found) ConPrint("  no match (索引 > 64 或对象布局不同)");
}

static void CmdNLog(int on)
{
    if (!g_arrSetHooked)
    {
        g_arrSetHooked = InstallInlineHook(ARRSET_ADDR, 5, (void*)Hook_ArraySet, &g_arrSetTramp);
        Log("[nwrite] hook installed=%d tramp=%p", (int)g_arrSetHooked, g_arrSetTramp);
    }
    g_arrLogOn = on ? 1 : 0;
    g_arrLogCount = 0;
    ConPrint("nlog %s", on ? "ON" : "OFF");
}

static void CmdNTrap()
{
    if (!g_nectarBound || !ReadablePtr((void*)g_nectarBound))
    {
        ConPrint("ntrap: nectar not bound");
        return;
    }
    TrapInstall();
    g_trapHit = 0;
    g_trapEip = 0;
    g_trapPage = g_nectarBound & 0xFFFFF000u;

    DWORD old = 0;
    if (!VirtualProtect((void*)g_trapPage, 0x1000, PAGE_READONLY, &old))
    {
        ConPrint("ntrap: VirtualProtect failed");
        return;
    }
    g_trapOldProt = old;
    g_trapActive = 1;
    ConPrint("ntrap armed on page %08X (waiting for game write...)", g_trapPage);
}

static void TrapReport()
{
    if (!g_trapHit) return;
    g_trapHit = 0;

    Log("[trap] write to %08X from EIP=%08X eax=%08X ebp=%u esi=%08X",
        g_trapFaultAddr, g_trapEip, g_trapEax, g_trapEbp, g_trapEsi);
    ConPrint("[trap] obj(esi)=%08X index(ebp)=%u data(eax)=%08X",
             g_trapEsi, g_trapEbp, g_trapEax);
    ConPrint("[trap] ret=%08X esp=%08X", g_trapStack[0], g_trapEsp);
    ConPrint("[trap] stack: %08X %08X %08X %08X",
             g_trapStack[1], g_trapStack[2], g_trapStack[3], g_trapStack[4]);
    char hex[80] = { 0 };
    for (int i = 0; i < 16; ++i)
        sprintf_s(hex + i * 3, 4, "%02X ", g_trapBytes[i]);
    Log("[trap] bytes: %s", hex);

    // 简单解码：找 modrm 里的 [reg+disp32] 或 [reg+disp8]
    ConPrint("[trap] EIP=%08X fault=%08X", g_trapEip, g_trapFaultAddr);
    ConPrint("[trap] %s", hex);
}

static void CmdNTest(DWORD addr)
{
    if (!addr || !ReadablePtr((void*)addr)) { ConPrint("ntest: bad addr"); return; }
    float v0 = *(float*)addr;
    float probe = v0 + 500.0f;
    *(float*)addr = probe;
    Sleep(350);
    float v1 = *(float*)addr;
    if (v1 == probe) ConPrint("ntest %08X: STAYS (authoritative) v0=%.1f", addr, v0);
    else            ConPrint("ntest %08X: REVERTED to %.1f (copy)", addr, v1);
    *(float*)addr = v0;
}

static void CmdNBond(float val)
{
    if (g_nbondPhase == 0)
    {
        ValScan(val, true);
        g_nbondPhase = 1;
        ConPrint("nbond step1: %d candidates for %.0f", g_valCount, val);
        ConPrint("  spend some nectar, then: nbond <new value>");
    }
    else
    {
        ValRefine(val, true);
        if (g_valCount == 1)
        {
            g_nectarBound = g_valCand[0];
            g_nbondPhase = 0;
            NectarSave();
            ConPrint("nbond OK: nectar @ %08X = %.0f (saved)", g_nectarBound, val);
        }
        else if (g_valCount == 0)
        {
            g_nbondPhase = 0;
            ConPrint("nbond: no match, restart with nbond <current>");
        }
        else
        {
            ConPrint("nbond: %d left, spend again then nbond <new>", g_valCount);
        }
    }
}

static void CmdNSnap()
{
    g_nsCount = 0;
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY)) &&
                  size <= 16u * 1024 * 1024;
        if (ok)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                float v = *(float*)q;
                if (!PlausibleNectar(v)) continue;
                if (g_nsCount >= NSNAP_MAX) break;
                g_nsAddr[g_nsCount] = (DWORD)q;
                g_nsVal[g_nsCount] = v;
                ++g_nsCount;
            }
        }
        addr = base + size;
    }
    ConPrint("snapshot: %d candidates", g_nsCount);
}

static void CmdNCheck()
{
    if (g_nsCount <= 0) { ConPrint("ncheck: 先跑 nsnap"); return; }
    int changed = 0;
    for (int i = 0; i < g_nsCount; ++i)
    {
        DWORD a = g_nsAddr[i];
        if (!ReadablePtr((void*)a)) continue;
        float now = *(float*)a;
        if (!PlausibleNectar(now) && now != 0.0f) continue;
        float d = now - g_nsVal[i];
        if (d < 0.0f) d = -d;
        if (d < 0.01f) continue;

        ++changed;
        if (changed <= 12)
            ConPrint("  %08X  %.1f -> %.1f  (d=%+.1f)", a, g_nsVal[i], now, now - g_nsVal[i]);
    }
    ConPrint("changed: %d / %d", changed, g_nsCount);
}

static void CmdNFind(float want)
{
    ConPrint("find %.1f ...", want);
    if (g_levelObj) ScanObjForValue("level", g_levelObj, 0x2000, want);
    if (g_levelObj)
    {
        DWORD p0 = Rd(g_levelObj, 0x22C, 0);
        DWORD p1 = Rd(g_levelObj, 0x230, 0);
        ScanObjForValue("player0", p0, 0x2000, want);
        ScanObjForValue("player1", p1, 0x2000, want);
    }
    if (ReadablePtr((void*)0x54398C))
    {
        DWORD gi = *(DWORD*)0x54398C;
        ScanObjForValue("giface", gi, 0x2000, want);
    }
}

static void CmdGiface()
{
    if (!ReadablePtr((void*)GIFACE_PTR_ADDR))
    {
        ConPrint("giface: 全局地址不可读");
        return;
    }
    DWORD obj = *(DWORD*)GIFACE_PTR_ADDR;
    ConPrint("[54398C] -> %08X", obj);
    if (!obj || !ReadablePtr((void*)obj)) return;

    ConPrint("  vtable = %08X", *(DWORD*)obj);

    // 找 0..9999 之间、整数型的浮点字段（花蜜候选）
    int shown = 0;
    for (int off = 0; off < 0x600 && shown < 24; off += 4)
    {
        DWORD raw = Rd(obj, off, 0);
        float v = *(float*)&raw;
        if (!(v >= 1.0f && v <= 9999.0f)) continue;
        float r = (float)(int)(v + 0.5f);
        if (v - r > 0.001f || r - v > 0.001f) continue;
        ConPrint("  +%03X = %.1f", off, v);
        ++shown;
    }
    if (!shown) ConPrint("  (没有整数型浮点候选)");
}

static void CmdNectarAddr()
{
    DWORD holderVal = 0;
    if (ReadablePtr((void*)g_nectarHolder)) holderVal = *(DWORD*)g_nectarHolder;
    ConPrint("holder %08X -> %08X", g_nectarHolder, holderVal);

    DWORD used = 0;
    float v = ReadNectar(&used);
    if (v < 0.0f) ConPrint("nectar: 读不到（地址失效）");
    else ConPrint("nectar = %.1f  (addr %08X)", v, used);

    if (holderVal && ReadablePtr((void*)holderVal))
        ConPrint("  holder value = %.1f", *(float*)holderVal);
    if (ReadablePtr((void*)g_nectarValueAddr))
        ConPrint("  fixed  value = %.1f", *(float*)g_nectarValueAddr);
}

static void CmdNectar()
{
    if (!g_levelObj) { ConPrint("nectar: no level (进关卡后再试)"); return; }

    for (int side = 0; side < 2; ++side)
    {
        DWORD player = Rd(g_levelObj, 0x22C + side * 4, 0);
        ConPrint("side %d player=%08X", side, player);
        if (!player || !ReadablePtr((void*)player)) continue;

        for (int off = 0; off < 0x300; off += 4)
        {
            DWORD raw = Rd(player, off, 0);
            float v = *(float*)&raw;
            if (!(v >= 0.0f && v <= 999.0f)) continue;
            float r = (float)(int)(v + 0.5f);
            if (v - r > 0.01f || r - v > 0.01f) continue;
            if (v == 0.0f) continue;
            ConPrint("  +%03X = %.1f", off, v);
        }
    }
}

static void CmdBugTable()
{
    if (!g_levelObj) { ConPrint("bugtable: no level"); return; }
    DWORD cnt = Rd(g_levelObj, 0x238, 0);
    DWORD arr = Rd(g_levelObj, 0x244, 0);
    ConPrint("level=%08X count=%u data=%08X", g_levelObj, cnt, arr);
    if (!arr || !ReadablePtr((void*)arr) || cnt > 512) return;

    for (DWORD i = 0; i < cnt; ++i)
    {
        DWORD obj = *(DWORD*)(arr + i * 4);
        if (!obj || !ReadablePtr((void*)obj)) { ConPrint("  [%2u] null", i); continue; }
        DWORD vt = *(DWORD*)obj;
        DWORD nm = *(DWORD*)(obj + 0x10);       // cString 对象
        char shown[48] = "?";
        DWORD sp = nm;
        if (sp && ReadablePtr((void*)sp))
        {
            const char* c = (const char*)sp;
            if ((unsigned char)c[0] < 32 || (unsigned char)c[0] > 126)
            {
                DWORD inner = *(DWORD*)sp;
                if (inner && ReadablePtr((void*)inner)) c = (const char*)inner;
            }
            int k = 0;
            for (; k < 40 && c[k] >= 32 && c[k] < 127; ++k) shown[k] = c[k];
            shown[k] = 0;
        }
        ConPrint("  [%2u] obj=%08X vt=%08X name=%s", i, obj, vt, shown);
    }
}
static void CmdLaneClear()
{
    if (!g_levelObj) { ConPrint("laneclear: no level"); return; }
    for (int f = 0; f <= 1; ++f)
    {
        for (int l = 0; l <= 2; ++l)
        {
            DWORD obj = CallLookupLane(g_levelObj, f, l);
            if (!obj) continue;
            float t = *(float*)(obj + 0x22C);
            *(float*)(obj + 0x22C) = 0.0f;
            ConPrint("  f%d l%d @%08X timer %.2f -> 0", f, l, obj, t);
        }
    }
}

// ---------------------------------------------------------------- 关卡 tick 钩子（B 方案）
static const DWORD TICK_ADDR = 0x481C1C;   // AI 出兵调度（每帧）
static const DWORD COBJ_ADDR = 0x4860D0;   // CreateObject
static void* g_tickTramp = nullptr;
static void* g_cobjTramp = nullptr;
static bool  g_tickHooked = false;
static bool  g_cobjHooked = false;
static volatile DWORD g_tickCount = 0;
static volatile DWORD g_cobjCount = 0;
static volatile DWORD g_cobjName = 0;

// 待执行的刷兵请求
static char  g_pendName[64] = "";
static int   g_pendCount = 0;
static int   g_pendFaction = 0;
static int   g_pendLane = 0;

struct GameCString { char* buf; int cap; };
static const DWORD CSTRING_CTOR = 0x4010E0;

// ESI = 目标 cString，栈参数 = char*
static void MakeCString(GameCString* out, const char* src)
{
    out->buf = nullptr;
    out->cap = 0;
    __asm
    {
        mov  eax, dword ptr [out]
        mov  edx, dword ptr [src]
        push esi
        push edi
        mov  esi, eax
        push edx
        call dword ptr [CSTRING_CTOR]
        add  esp, 4
        pop  edi
        pop  esi
    }
}

static void FlushSpawnQueue()
{
    if (g_pendCount <= 0) return;
    int n = g_pendCount;
    g_pendCount = 0;
    if (!g_spawnTramp || !g_levelObj) return;

    GameCString cstr;
    MakeCString(&cstr, g_pendName);
    Log("[queue] name=%s cstr.buf=%08X", g_pendName, (DWORD)cstr.buf);
    if (cstr.buf && ReadablePtr(cstr.buf))
        Log("[queue] cstr content='%s'", cstr.buf);

    for (int i = 0; i < n; ++i)
    {
        __asm
        {
            push 0
            push 0
            mov  eax, dword ptr [g_pendLane]
            push eax
            mov  eax, dword ptr [g_pendFaction]
            push eax
            lea  eax, cstr
            push eax
            mov  ecx, dword ptr [g_levelObj]
            call Hook_Spawn
        }
    }
}

extern "C" __declspec(naked) void Hook_LevelTick()
{
    __asm
    {
        inc  dword ptr [g_tickCount]
        pushad
        call FlushSpawnQueue
        popad
        jmp  dword ptr [g_tickTramp]
    }
}

static void C_RecordCreate(DWORD namePtr)
{
    ++g_cobjCount;
    g_cobjName = namePtr;
    if (!namePtr || !ReadablePtr((void*)namePtr)) return;
    const char* c = (const char*)namePtr;
    char buf[48] = { 0 };
    int k = 0;
    for (; k < 40; ++k)
    {
        char ch = c[k];
        if (!ch) break;
        if (ch < 32 || ch > 126) { k = 0; break; }
        buf[k] = ch;
    }
    if (k >= 1) Log("[create] %s", buf);
}

extern "C" __declspec(naked) void Hook_CreateObject()
{
    __asm
    {
        pushad
        push dword ptr [esp + 36]
        call C_RecordCreate
        add  esp, 4
        popad
        jmp  dword ptr [g_cobjTramp]
    }
}

static void InstallTickHooks()
{
    if (!g_tickHooked)
        g_tickHooked = InstallInlineHook(TICK_ADDR, 7, (void*)Hook_LevelTick, &g_tickTramp);
    if (!g_cobjHooked)
        g_cobjHooked = InstallInlineHook(COBJ_ADDR, 7, (void*)Hook_CreateObject, &g_cobjTramp);
    Log("[tick] hooks tick=%d cobj=%d", (int)g_tickHooked, (int)g_cobjHooked);
}


static void InstallSpawnHook()
{
    if (g_spawnHooked) return;
    g_spawnHooked = InstallInlineHook(SPAWN_ADDR, SPAWN_LEN, (void*)Hook_Spawn, &g_spawnTramp);
    Log("[spawn] cLevel::Spawn hook=%d", (int)g_spawnHooked);
}

// Spawn(char* name, int faction, int lane, char isBuilding, char flag2)，callee 清理 0x14
static int DoSpawn(const char* name, int faction, int lane)
{
    if (!g_spawnTramp || !g_levelObj) return -1;
    static char buf[64];
    strcpy_s(buf, name);

    __asm
    {
        push 0
        push 0
        mov  eax, dword ptr [lane]
        push eax
        mov  eax, dword ptr [faction]
        push eax
        lea  eax, [buf]
        push eax
        mov  ecx, dword ptr [g_levelObj]
        call Hook_Spawn                 ; 钩子内跳到 trampoline，便于计数
    }
    return 0;
}


static void InstallAttackHook()
{
    if (g_atkHooked) return;
    g_atkHooked = InstallInlineHook(0x4A8840, 6, (void*)Hook_Attack, &g_atkTramp);
    Log("[extra] attack hook=%d", (int)g_atkHooked);
}

// ---------------------------------------------------------------- 暴击 / 吸血
static float g_critChance = 0.0f;     // 0~1
static float g_critMult   = 2.0f;
static volatile DWORD g_critCount = 0;
static volatile float g_dmgAccum = 0.0f;
static DWORD g_randState = 0x12345678;

static float Rand01()
{
    g_randState = g_randState * 1664525u + 1013904223u;
    return (float)((g_randState >> 8) & 0xFFFFFF) / 16777216.0f;
}

extern "C" float __cdecl C_ApplyCrit(float dmg)
{
    if (g_critChance > 0.001f && Rand01() < g_critChance)
    {
        ++g_critCount;
        return dmg * g_critMult;
    }
    return dmg;
}

// 受伤单位环形缓冲（由伤害钩子写入）
#define UNIT_SLOTS 6
static volatile DWORD g_unitPtr[UNIT_SLOTS] = { 0 };
static volatile float g_unitHp[UNIT_SLOTS] = { 0 };
static volatile float g_unitMaxHp[UNIT_SLOTS] = { 0 };
static volatile DWORD g_unitSlot = 0;
static float g_speed = 1.0f;   // 游戏速度倍率
static bool  g_panelOpen = false;
static bool  g_mouseDown = false;
static int   g_hoverBtn = -1;
static char  g_panelMsg[96] = "";
static int   g_dragSlider = -1;
static bool  g_mouseBlock = false;   // 默认关闭（vtable 补丁偶发崩溃）
static int   g_diHookCount = 0;
static bool  g_mouseHookOn = false;   // 需要显式开启
static int   g_autoRevive = -1;   // -1=关，0/1=只复活该阵营

#define MAX_FOUND 64
static DWORD g_found[MAX_FOUND] = { 0 };
static int   g_foundCount = 0;


// ---------------------------------------------------------------- 控制台状态
static bool  g_consoleOpen = false;
static char  g_input[96] = "";
static int   g_inputLen = 0;
static char  g_log[16][96];
static int   g_logCount = 0;
static bool  g_keyDown[256] = { false };


static const int CELL_W = 18, CELL_H = 30;
static const int COLS = 16, ROWS = 6;

void Log(const char* fmt, ...);

// 前置声明（实现放在文件后部）
static const DWORD PROJ_ADDR = 0x4A71C0;
static const int   PROJ_LEN = 7;
static bool InstallInlineHook(DWORD target, int copyLen, void* hookFn, void** trampOut);
extern "C" void Hook_Projectile();

static const DWORD DMG_ADDR = 0x4A69E0;
static const int   DMG_LEN = 6;
extern "C" void Hook_Damage();
static bool ReadablePtr(const void* p);
static void ConPrint(const char* fmt, ...);
static int AutoReviveTick();
static void RebaseSpeed(float newSpeed);
static void InstallMouseHook();
static void RebaseTick();
static void InstallTickHook();
static bool PatchIAT(const char* funcName, void* newFn, void** oldFn);
static void DrawCheatPanel(IDirect3DDevice9* dev, int vpW, int vpH);
static void UpdateMouse();

// ---------------------------------------------------------------- GetTickCount 缩放
static DWORD (WINAPI* g_realTick)(void) = nullptr;
static DWORD g_tcBaseReal = 0;
static double g_tcBaseVirt = 0.0;
static bool  g_tcInited = false;

static void RebaseTick()
{
    if (!g_realTick) return;
    DWORD now = g_realTick();
    if (!g_tcInited)
    {
        g_tcInited = true;
        g_tcBaseReal = now;
        g_tcBaseVirt = (double)now;
    }
    else
    {
        double dt = (double)(DWORD)(now - g_tcBaseReal);
        g_tcBaseVirt += dt * (double)g_speed;
        g_tcBaseReal = now;
    }
}

static DWORD WINAPI Hook_GetTickCount(void)
{
    if (!g_realTick) return 0;
    DWORD now = g_realTick();
    if (!g_tcInited) { RebaseTick(); return (DWORD)g_tcBaseVirt; }
    double dt = (double)(DWORD)(now - g_tcBaseReal);
    return (DWORD)(g_tcBaseVirt + dt * (double)g_speed);
}

static void InstallTickHook()
{
    if (g_realTick) return;
    void* old = nullptr;
    if (PatchIAT("GetTickCount", (void*)Hook_GetTickCount, &old))
    {
        g_realTick = (DWORD(WINAPI*)(void))old;
        Log("[speed] GetTickCount hooked, real=%p", old);
    }
    else Log("[speed] GetTickCount patch failed");
}

static void InstallSpeedHook();
// ---------------------------------------------------------------- 前台检查
static HWND g_gameHwnd = nullptr;

static bool GameFocused()
{
    if (!g_gameHwnd || !IsWindow(g_gameHwnd))
        g_gameHwnd = FindWindowA("VoidEngine", nullptr);
    if (!g_gameHwnd) return true;                 // 找不到就不过滤
    return GetForegroundWindow() == g_gameHwnd;
}

// ---------------------------------------------------------------- 无边框全屏
// 策略：只在游戏"请求独占全屏"时，把 D3D 参数改成
//   窗口化 + 后备缓冲 = 屏幕原生分辨率 + 无边框弹窗
// 游戏自己选"窗口模式"时完全不动，保持原样。
static bool g_borderless = true;
static bool g_blApplied = false;

static void MakeWindowBorderless()
{
    if (!g_gameHwnd || !IsWindow(g_gameHwnd))
        g_gameHwnd = FindWindowA("VoidEngine", nullptr);
    if (!g_gameHwnd) return;

    LONG_PTR style = GetWindowLongPtrW(g_gameHwnd, GWL_STYLE);
    LONG_PTR want = (style & ~(WS_CAPTION | WS_THICKFRAME | WS_MINIMIZEBOX |
                               WS_MAXIMIZEBOX | WS_SYSMENU | WS_BORDER |
                               WS_DLGFRAME | WS_POPUP)) | WS_POPUP | WS_VISIBLE;
    if (style != want) SetWindowLongPtrW(g_gameHwnd, GWL_STYLE, want);

    int sw = GetSystemMetrics(SM_CXSCREEN);
    int sh = GetSystemMetrics(SM_CYSCREEN);
    RECT rc;
    GetWindowRect(g_gameHwnd, &rc);
    if (rc.left != 0 || rc.top != 0 ||
        (rc.right - rc.left) != sw || (rc.bottom - rc.top) != sh)
    {
        SetWindowPos(g_gameHwnd, HWND_TOP, 0, 0, sw, sh,
                     SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOOWNERZORDER);
    }
    g_blApplied = true;
    Log("[borderless] applied: %dx%d popup", sw, sh);
}

// 返回 true 表示这次是"全屏 -> 无边框窗口"的转换
static bool ConvertPresentParams(D3DPRESENT_PARAMETERS* pp)
{
    if (!g_borderless || !pp) return false;
    if (pp->Windowed) return false;                 // 本来就是窗口 -> 不动

    pp->Windowed = TRUE;
    pp->BackBufferWidth = (UINT)GetSystemMetrics(SM_CXSCREEN);
    pp->BackBufferHeight = (UINT)GetSystemMetrics(SM_CYSCREEN);
    pp->FullScreen_RefreshRateInHz = 0;
    pp->PresentationInterval = D3DPRESENT_INTERVAL_IMMEDIATE;
    Log("[borderless] fullscreen -> windowed %ux%u (native, popup)",
        pp->BackBufferWidth, pp->BackBufferHeight);
    return true;
}

static void BorderlessSet(bool on)
{
    g_borderless = on;
    Log("[borderless] %s", on ? "ON" : "OFF");
    ConPrint("borderless %s（下次进关卡/切换全屏时生效）", on ? "ON" : "OFF");
}

// ---------------------------------------------------------------- 后台继续运行
// 让游戏在失去焦点时仍然推进关卡（不暂停）
static bool   g_keepRunning = false;
static bool   g_keepPatched = false;
static WNDPROC g_oldWndProc = nullptr;

typedef HWND(WINAPI* PFN_GETFOREGROUND)(void);
typedef HWND(WINAPI* PFN_GETACTIVEWIN)(void);
static PFN_GETFOREGROUND g_realGetFG = nullptr;
static PFN_GETACTIVEWIN   g_realGetAW = nullptr;

static HWND WINAPI KeepGetForegroundWindow(void)
{
    if (g_keepRunning && g_gameHwnd) return g_gameHwnd;
    return g_realGetFG ? g_realGetFG() : nullptr;
}

static HWND WINAPI KeepGetActiveWindow(void)
{
    if (g_keepRunning && g_gameHwnd) return g_gameHwnd;
    return g_realGetAW ? g_realGetAW() : nullptr;
}

static LRESULT CALLBACK KeepRunWndProc(HWND h, UINT msg, WPARAM wp, LPARAM lp)
{
    if (g_keepRunning)
    {
        if (msg == WM_ACTIVATEAPP && !wp) return 0;
        if (msg == WM_KILLFOCUS) return 0;
        if (msg == WM_ACTIVATE && LOWORD(wp) == WA_INACTIVE) return 0;
        if (msg == WM_NCACTIVATE && !wp) return 1;
    }
    return g_oldWndProc ? CallWindowProcW(g_oldWndProc, h, msg, wp, lp)
                        : DefWindowProcW(h, msg, wp, lp);
}

// 替换游戏 IAT 里的 GetForegroundWindow / GetActiveWindow
static void PatchUser32Iat()
{
    HMODULE mod = GetModuleHandleA(nullptr);
    if (!mod) return;
    auto dos = (IMAGE_DOS_HEADER*)mod;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return;
    auto nt = (IMAGE_NT_HEADERS*)((BYTE*)mod + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return;

    auto& dir = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (!dir.VirtualAddress) return;
    auto imp = (IMAGE_IMPORT_DESCRIPTOR*)((BYTE*)mod + dir.VirtualAddress);

    for (; imp->Name; ++imp)
    {
        const char* dll = (const char*)((BYTE*)mod + imp->Name);
        if (_stricmp(dll, "USER32.dll") != 0) continue;

        auto thunk = (IMAGE_THUNK_DATA*)((BYTE*)mod + imp->FirstThunk);
        auto orig = imp->OriginalFirstThunk
                  ? (IMAGE_THUNK_DATA*)((BYTE*)mod + imp->OriginalFirstThunk)
                  : thunk;
        for (; thunk->u1.Function; ++thunk, ++orig)
        {
            if (orig->u1.Ordinal & IMAGE_ORDINAL_FLAG) continue;
            auto ibn = (IMAGE_IMPORT_BY_NAME*)((BYTE*)mod + orig->u1.AddressOfData);
            const char* fn = (const char*)ibn->Name;
            void* repl = nullptr;
            if (_stricmp(fn, "GetForegroundWindow") == 0)
            {
                g_realGetFG = (PFN_GETFOREGROUND)thunk->u1.Function;
                repl = (void*)KeepGetForegroundWindow;
            }
            else if (_stricmp(fn, "GetActiveWindow") == 0)
            {
                g_realGetAW = (PFN_GETACTIVEWIN)thunk->u1.Function;
                repl = (void*)KeepGetActiveWindow;
            }
            if (!repl) continue;

            DWORD oldProt = 0;
            if (VirtualProtect(&thunk->u1.Function, sizeof(void*), PAGE_READWRITE, &oldProt))
            {
                thunk->u1.Function = (ULONG_PTR)repl;
                VirtualProtect(&thunk->u1.Function, sizeof(void*), oldProt, &oldProt);
                Log("[keeprun] IAT patched: %s", fn);
            }
        }
    }
}

static void KeepRunSet(bool on)
{
    if (!g_gameHwnd || !IsWindow(g_gameHwnd))
        g_gameHwnd = FindWindowA("VoidEngine", nullptr);

    if (!g_keepPatched)
    {
        PatchUser32Iat();
        if (g_gameHwnd && IsWindow(g_gameHwnd))
        {
            g_oldWndProc = (WNDPROC)SetWindowLongPtrW(g_gameHwnd, GWLP_WNDPROC,
                                                      (LONG_PTR)KeepRunWndProc);
            Log("[keeprun] wndproc subclassed hwnd=%p old=%p", g_gameHwnd, g_oldWndProc);
        }
        g_keepPatched = true;
    }
    g_keepRunning = on;
    Log("[keeprun] %s", on ? "ON" : "OFF");
    ConPrint("keeprun %s — 切到别的窗口后关卡是否继续运行", on ? "ON" : "OFF");
}


static void ConsoleUpdate();
extern "C" void Hook_NewBug();
static void DrawConsoleUnused(IDirect3DDevice9* dev, int vpW, int vpH);

// ---------------------------------------------------------------- 工具
static void** vtable(void* obj) { return *(void***)obj; }

static bool PatchPointer(void** slot, void* newFn, void** oldFn)
{
    DWORD old = 0;
    if (!VirtualProtect(slot, sizeof(void*), PAGE_EXECUTE_READWRITE, &old)) return false;
    if (oldFn) *oldFn = *slot;
    *slot = newFn;
    VirtualProtect(slot, sizeof(void*), old, &old);
    return true;
}

void Log(const char* fmt, ...)
{
    char buf[512];
    va_list ap; va_start(ap, fmt);
    vsnprintf_s(buf, sizeof(buf), _TRUNCATE, fmt, ap);
    va_end(ap);

    char path[MAX_PATH];
    GetModuleFileNameA(nullptr, path, MAX_PATH);
    char* slash = strrchr(path, '\\');
    if (slash) *(slash + 1) = 0;
    strcat_s(path, "hook_log.txt");

    FILE* f = nullptr;
    if (fopen_s(&f, path, "a") == 0 && f) { fprintf(f, "%s\n", buf); fclose(f); }
}

// ---------------------------------------------------------------- BMP
static bool SaveBmp(const char* path, const void* bits, int w, int h, int pitch)
{
    FILE* f = nullptr;
    if (fopen_s(&f, path, "wb") != 0 || !f) return false;
    const int rowSize = w * 3, pad = (4 - (rowSize % 4)) % 4;
    const int dataSize = (rowSize + pad) * h, fileSize = 54 + dataSize;
    unsigned char head[54] = { 0 };
    head[0] = 'B'; head[1] = 'M';
    memcpy(head + 2, &fileSize, 4);
    int off = 54; memcpy(head + 10, &off, 4);
    int ih = 40; memcpy(head + 14, &ih, 4);
    memcpy(head + 18, &w, 4); memcpy(head + 22, &h, 4);
    short planes = 1, bpp = 24;
    memcpy(head + 26, &planes, 2); memcpy(head + 28, &bpp, 2);
    memcpy(head + 34, &dataSize, 4);
    fwrite(head, 1, 54, f);
    unsigned char zero[4] = { 0, 0, 0, 0 };
    const unsigned char* src = (const unsigned char*)bits;
    for (int y = h - 1; y >= 0; --y)
    {
        const unsigned char* row = src + (size_t)y * pitch;
        for (int x = 0; x < w; ++x) fwrite(row + x * 4, 1, 3, f);
        if (pad) fwrite(zero, 1, pad, f);
    }
    fclose(f);
    return true;
}

// ---------------------------------------------------------------- 着色器
static const char* VS_SRC =
    "float4 c0 : register(c0);\n"
    "struct VSOut { float4 pos : POSITION; float4 color : COLOR0; float2 uv : TEXCOORD0; };\n"
    "VSOut main(float4 pos : POSITION, float4 color : COLOR0, float2 uv : TEXCOORD0)\n"
    "{\n"
    "    VSOut o;\n"
    "    o.pos = float4(pos.x * c0.x + c0.z, pos.y * c0.y + c0.w, 0.0, 1.0);\n"
    "    o.color = color;\n"
    "    o.uv = uv;\n"
    "    return o;\n"
    "}\n";

static const char* PS_SRC =
    "sampler2D tex0 : register(s0);\n"
    "float4 main(float4 color : COLOR0, float2 uv : TEXCOORD0) : COLOR\n"
    "{\n"
    "    float4 t = tex2D(tex0, uv);\n"
    "    float lum = dot(t.rgb, float3(0.3333, 0.3333, 0.3333));\n"
    "    return float4(t.rgb * color.rgb, lum * color.a);\n"
    "}\n";

static bool CompileShader(IDirect3DDevice9* dev, const char* src, const char* entry,
                          const char* target, bool pixel)
{
    HMODULE comp = LoadLibraryA("d3dcompiler_47.dll");
    if (!comp) comp = LoadLibraryA("d3dcompiler_43.dll");
    if (!comp) { Log("[shader] compiler dll missing"); return false; }

    PFN_D3DCOMPILE compile = (PFN_D3DCOMPILE)GetProcAddress(comp, "D3DCompile");
    if (!compile) { Log("[shader] D3DCompile missing"); return false; }

    void* code = nullptr;
    void* err = nullptr;
    HRESULT hr = compile(src, strlen(src), "bb", nullptr, nullptr,
                         entry, target, 0, 0, &code, &err);
    if (FAILED(hr) || !code)
    {
        Log("[shader] compile failed hr=0x%08X", (unsigned)hr);
        return false;
    }

    // ID3D10Blob: IUnknown(0..2), GetBufferPointer(3), GetBufferSize(4)
    void** vt = *(void***)code;
    typedef void* (__stdcall* PFN_GETPTR)(void*);
    typedef SIZE_T(__stdcall* PFN_GETSIZE)(void*);
    PFN_GETPTR getPtr = (PFN_GETPTR)vt[3];
    PFN_GETSIZE getSize = (PFN_GETSIZE)vt[4];
    if (!getPtr || !getSize) { Log("[shader] blob vtable bad"); return false; }

    void* buf = getPtr(code);
    SIZE_T size = getSize(code);

    HRESULT chr = pixel
        ? dev->CreatePixelShader((const DWORD*)buf, &g_ps)
        : dev->CreateVertexShader((const DWORD*)buf, &g_vs);
    Log("[shader] %s %s -> hr=0x%08X size=%u", pixel ? "ps" : "vs", target, (unsigned)chr, (unsigned)size);
    return SUCCEEDED(chr);
}

// 带上传的版本（DIBSection 与纹理拷贝在同一函数内完成）
static void BuildFontAtlas2(IDirect3DDevice9* dev)
{
    const int W = COLS * CELL_W, H = ROWS * CELL_H;

    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = W;
    bi.bmiHeader.biHeight = -H;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;

    void* bits = nullptr;
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP dib = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (!dib || !bits) { if (dc) DeleteDC(dc); Log("[font] dib failed"); return; }

    Log("[cjk] dib=%dx%d bits=%p", W, H, bits);
    HGDIOBJ oldBmp = SelectObject(dc, dib);
    memset(bits, 0, (size_t)W * H * 4);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(255, 255, 255));
    HFONT font = CreateFontA(CELL_H - 8, 0, 0, 0, FW_BOLD, 0, 0, 0, DEFAULT_CHARSET,
                             OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
                             FF_DONTCARE, "Consolas");
    Log("[cjk] font=%p", font);
    HGDIOBJ oldFont = SelectObject(dc, font);
    for (int i = 0; i < COLS * ROWS; ++i)
    {
        int code = 32 + i;
        if (code > 126) break;
        char ch[2] = { (char)code, 0 };
        TextOutA(dc, (i % COLS) * CELL_W + 1, (i / COLS) * CELL_H, ch, 1);
    }
    GdiFlush();

    const unsigned int* px = (const unsigned int*)bits;
    int nonzero = 0;
    for (int i = 0; i < W * H; ++i) if (px[i] & 0x00FFFFFF) ++nonzero;

    if (SUCCEEDED(dev->CreateTexture(W, H, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED, &g_fontTex, nullptr)))
    {
        D3DLOCKED_RECT lr;
        if (SUCCEEDED(g_fontTex->LockRect(0, &lr, nullptr, 0)))
        {
            for (int y = 0; y < H; ++y)
                memcpy((unsigned char*)lr.pBits + (size_t)y * lr.Pitch,
                       (const unsigned char*)bits + (size_t)y * W * 4, (size_t)W * 4);
            g_fontTex->UnlockRect(0);
        }
    }

    Log("[cjk] text done");
    SelectObject(dc, oldFont);
    DeleteObject(font);
    SelectObject(dc, oldBmp);
    DeleteObject(dib);
    DeleteDC(dc);

    Log("[font] atlas %dx%d nonblack=%d tex=%p", W, H, nonzero, g_fontTex);
}

// ---------------------------------------------------------------- 顶点
struct OV_VERT { float x, y, z, rhw; DWORD color; float u, v; };
#define OV_FVF (D3DFVF_XYZRHW | D3DFVF_DIFFUSE | D3DFVF_TEX1)

static void DrawStr(IDirect3DDevice9* dev, int x, int y, const char* text, DWORD color)
{
    if (!text || !g_fontTex || !g_vs || !g_ps)
    {
        if (!text) return;
        // 着色器不可用时退化为色块占位，至少能看出位置
        for (const char* p = text; *p; ++p)
        {
            OV_VERT q[4] = {
                { (float)x,        (float)y,        0,1, color, 0,0 },
                { (float)x+8,      (float)y,        0,1, color, 0,0 },
                { (float)x,        (float)y+14,     0,1, color, 0,0 },
                { (float)x+8,      (float)y+14,     0,1, color, 0,0 },
            };
            dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
            x += 9;
        }
        return;
    }

    for (const char* p = text; *p; ++p)
    {
        int c = (unsigned char)*p;
        if (c < 32 || c > 126) c = '?';
        int idx = c - 32;
        float u0 = (float)((idx % COLS) * CELL_W) / (float)(COLS * CELL_W);
        float v0 = (float)((idx / COLS) * CELL_H) / (float)(ROWS * CELL_H);
        float u1 = u0 + (float)CELL_W / (float)(COLS * CELL_W);
        float v1 = v0 + (float)CELL_H / (float)(ROWS * CELL_H);

        OV_VERT q[4] = {
            { (float)x,               (float)y,               0,1, color, u0, v0 },
            { (float)x + CELL_W,      (float)y,               0,1, color, u1, v0 },
            { (float)x,               (float)y + CELL_H,      0,1, color, u0, v1 },
            { (float)x + CELL_W,      (float)y + CELL_H,      0,1, color, u1, v1 },
        };
        dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
        x += CELL_W;
    }
}

static void DrawBox(IDirect3DDevice9* dev, int x, int y, int w, int h, DWORD color)
{
    OV_VERT q[4] = {
        { (float)x,     (float)y,     0,1, color, 0,0 },
        { (float)x + w, (float)y,     0,1, color, 0,0 },
        { (float)x,     (float)y + h, 0,1, color, 0,0 },
        { (float)x + w, (float)y + h, 0,1, color, 0,0 },
    };
    dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
}

// ---------------------------------------------------------------- 初始化
static void EnsureReady(IDirect3DDevice9* dev)
{
    if (g_ready) return;
    g_ready = true;

    BuildFontAtlas2(dev);

    CompileShader(dev, VS_SRC, "main", "vs_2_0", false);
    CompileShader(dev, PS_SRC, "main", "ps_2_0", true);

    Log("[init] ready tex=%p vs=%p ps=%p", g_fontTex, g_vs, g_ps);

    if (!g_projHooked)
    {
        g_projHooked = InstallInlineHook(PROJ_ADDR, PROJ_LEN, (void*)Hook_Projectile, &g_projTramp);
    }
    if (!g_dmgHooked)
    {
        g_dmgHooked = InstallInlineHook(DMG_ADDR, DMG_LEN, (void*)Hook_Damage, &g_dmgTramp);
    }
    InstallSpeedHook();
    if (!g_newBugHooked)
    {
        g_newBugHooked = InstallInlineHook(NEWBUG_ADDR, NEWBUG_LEN, (void*)Hook_NewBug, &g_newBugTramp);
    }
}

// ---------------------------------------------------------------- 光环可见范围
// 光环是半径 x 的球，可见范围 = 该球在当前视角下的投影（屏幕上的圆）
static void DrawAuras(IDirect3DDevice9* dev, int vpW, int vpH)
{
    if (!g_auraVis || g_auraCount == 0) return;
    if (!g_haveView || !g_haveProj || !g_vs || !g_ps) return;

    // 合成 view * proj（D3D 行向量：v' = v * V * P）
    float M[16];
    for (int i = 0; i < 4; ++i)
        for (int j = 0; j < 4; ++j)
        {
            float acc = 0.0f;
            for (int k = 0; k < 4; ++k) acc += g_viewM[i * 4 + k] * g_projM[k * 4 + j];
            M[i * 4 + j] = acc;
        }

    auto project = [&](float wx, float wy, float wz, float* sx, float* sy) -> bool
    {
        float cx = wx * M[0] + wy * M[4] + wz * M[8] + M[12];
        float cy = wx * M[1] + wy * M[5] + wz * M[9] + M[13];
        float cw = wx * M[3] + wy * M[7] + wz * M[11] + M[15];
        if (cw <= 0.001f) return false;
        *sx = (cx / cw * 0.5f + 0.5f) * (float)vpW;
        *sy = (0.5f - cy / cw * 0.5f) * (float)vpH;
        return true;
    };

    // 相机右向量（视矩阵第一行）= 球面上垂直视线方向的偏移
    float rx = g_viewM[0], ry = g_viewM[4], rz = g_viewM[8];

    dev->SetVertexShader(nullptr);
    dev->SetPixelShader(nullptr);
    dev->SetTexture(0, nullptr);
    dev->SetFVF(OV_FVF);
    dev->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE);
    dev->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
    dev->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);

    for (int i = 0; i < g_knownCount; ++i)
    {
        DWORD u = g_known[i].ptr;
        if (!UnitAlive(u)) continue;
        const char* nm = UnitNameOf(u);
        if (!nm || !*nm) continue;

        for (int k = 0; k < g_auraCount; ++k)
        {
            AuraDef* a = &g_auras[k];
            if (strcmp(a->unit, nm) != 0) continue;

            float x, y, z;
            UnitPos(u, &x, &y, &z);
            float sx, sy, sx2, sy2;
            if (!project(x, y, z, &sx, &sy)) continue;
            // 球半径在屏幕上对应的像素长度
            if (!project(x + rx * a->radius, y + ry * a->radius,
                         z + rz * a->radius, &sx2, &sy2)) continue;
            float dxr = sx2 - sx, dyr = sy2 - sy;
            float R = sqrtf(dxr * dxr + dyr * dyr);
            if (!(R == R)) continue;                  // NaN 直接跳过（否则会画出 NaN 顶点）
            if (!(R >= 4.0f && R <= 3000.0f)) continue;

            DWORD col = 0xA0FFFFFF;
            switch (a->type)
            {
            case 1: col = 0xA000FF80; break;
            case 2: col = 0xA0FFCC33; break;
            case 3: col = 0xA033CCFF; break;
            case 4: col = 0xA0FF5050; break;
            case 5: col = 0xA0CC66FF; break;
            }

            const int SEG = 64;
            const float THICK = 2.0f;
            for (int t = 0; t < SEG; ++t)
            {
                float a0 = (float)t * 6.2831853f / SEG;
                float a1 = (float)(t + 1) * 6.2831853f / SEG;
                float x0 = sx + R * cosf(a0), y0 = sy + R * sinf(a0);
                float x1 = sx + R * cosf(a1), y1 = sy + R * sinf(a1);
                float ddx = x1 - x0, ddy = y1 - y0;
                float len = sqrtf(ddx * ddx + ddy * ddy);
                if (len < 0.001f) continue;
                float nx = -ddy / len * THICK, ny = ddx / len * THICK;
                OV_VERT q[4] = {
                    { x0 + nx, y0 + ny, 0, 1, col, 0, 0 },
                    { x1 + nx, y1 + ny, 0, 1, col, 0, 0 },
                    { x0 - nx, y0 - ny, 0, 1, col, 0, 0 },
                    { x1 - nx, y1 - ny, 0, 1, col, 0, 0 },
                };
                dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
            }
        }
    }
    dev->SetTexture(0, g_fontTex);
}

// ---------------------------------------------------------------- 覆盖层
static void DrawOverlay(IDirect3DDevice9* dev)
{
    D3DVIEWPORT9 vp;
    if (FAILED(dev->GetViewport(&vp))) return;

    // 保存状态
    DWORD sBlend = 0, sSrc = 0, sDst = 0, sZ = 0, sLight = 0, sCull = 0, sCv = 0;
    dev->GetRenderState(D3DRS_ALPHABLENDENABLE, &sBlend);
    dev->GetRenderState(D3DRS_SRCBLEND, &sSrc);
    dev->GetRenderState(D3DRS_DESTBLEND, &sDst);
    dev->GetRenderState(D3DRS_ZENABLE, &sZ);
    dev->GetRenderState(D3DRS_LIGHTING, &sLight);
    dev->GetRenderState(D3DRS_CULLMODE, &sCull);
    dev->GetRenderState(D3DRS_COLORVERTEX, &sCv);
    IDirect3DPixelShader9* oPs = nullptr; dev->GetPixelShader(&oPs);
    IDirect3DVertexShader9* oVs = nullptr; dev->GetVertexShader(&oVs);
    IDirect3DBaseTexture9* oTex = nullptr; dev->GetTexture(0, &oTex);

    // 统计
    DWORD now = GetTickCount();
    if (g_lastTick == 0) { g_lastTick = now; g_lastFrames = (int)g_frames; }
    if (now - g_lastTick >= 500)
    {
        g_fps = (float)(g_frames - g_lastFrames) * 1000.f / (float)(now - g_lastTick);
        g_lastTick = now; g_lastFrames = (int)g_frames;
    }

    dev->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE);
    dev->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
    dev->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
    dev->SetRenderState(D3DRS_ZENABLE, FALSE);
    dev->SetRenderState(D3DRS_LIGHTING, FALSE);
    dev->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
    dev->SetRenderState(D3DRS_COLORVERTEX, TRUE);
    dev->SetTextureStageState(1, D3DTSS_COLOROP, D3DTOP_DISABLE);
    dev->SetTextureStageState(2, D3DTSS_COLOROP, D3DTOP_DISABLE);
    dev->SetTextureStageState(3, D3DTSS_COLOROP, D3DTOP_DISABLE);
    dev->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_LINEAR);
    dev->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR);
    dev->SetFVF(OV_FVF);

    // 视口常量（屏幕坐标 → 裁剪空间）
    float c0[4] = { 2.0f / (float)vp.Width, -2.0f / (float)vp.Height, -1.0f, 1.0f };
    float c1[4] = { 0.f, 1.f, 0.f, 0.f };
    float c2[4] = { 0.3333f, 0.3333f, 0.3333f, 0.f };

    if (g_overlay)
    {
        const int LINE = 36;
        const int TOP  = 12;
        const int PAD  = 14;

        dev->SetVertexShader(nullptr);
        dev->SetPixelShader(nullptr);
        DrawBox(dev, 8, 8, 620, LINE * 8 + PAD * 2, 0xB0000000);

        if (g_vs && g_ps && g_fontTex)
        {
            dev->SetVertexShader(g_vs);
            dev->SetPixelShader(g_ps);
            dev->SetVertexShaderConstantF(0, c0, 1);
            dev->SetVertexShaderConstantF(1, c1, 1);
            dev->SetPixelShaderConstantF(2, c2, 1);
            dev->SetTexture(0, g_fontTex);

            int y = TOP;
            char buf[256];

            DrawStr(dev, 16, y, "BugBits Hook v7.3", 0xFF66FF88);     y += LINE;
            sprintf_s(buf, "FPS %.0f   frames %llu", g_fps, g_frames);
            DrawStr(dev, 16, y, buf, 0xFFDDDDDD);                      y += LINE;
            sprintf_s(buf, "screen %u x %u", vp.Width, vp.Height);
            DrawStr(dev, 16, y, buf, 0xFFDDDDDD);                      y += LINE;
            sprintf_s(buf, "proj hook %u   dmg hook %u", g_projCalls, g_dmgCalls);
            DrawStr(dev, 16, y, buf, 0xFF88CCFF);                      y += LINE;
            sprintf_s(buf, "dmg %.2fx  speed %.2fx  units %d", g_dmgMul, g_speed, g_foundCount);
            DrawStr(dev, 16, y, buf, g_dmgHooked ? 0xFFFFAA66 : 0xFFFF6666); y += LINE;
            DrawStr(dev, 16, y, "F1 hide  F2 mem  F3 x  F4 console  F12 shot", 0xFFFFFF66); y += LINE;
            DrawStr(dev, 16, y, g_msg[0] ? g_msg : "", 0xFFAAAAAA);    y += LINE;

            dev->SetTexture(0, nullptr);
        }
    }

    // 控制台（独立于 F1 开关）
    static bool s_unitInit = false;
    if (!s_unitInit) { s_unitInit = true; LoadUnitDefs(); NectarLoad();
        for (int i = 0; i < g_btnCNCount; ++i) CjkAddText(g_btnCN[i]);
        CjkAddText(L"作弊面板单位自动复活伤害速度开关光显示关开");
        BuildCjkAtlas(dev); }
    NectarTick();
    TrapReport();
    AuraTick();
    LevelEndCheck();
    DrawAuras(dev, (int)vp.Width, (int)vp.Height);
    UnitPanelUpdate((int)vp.Width);
    UnitPanelDraw(dev, (int)vp.Width, (int)vp.Height);

    InstallMouseHook();
    static bool s_extraInit = false;
    if (!s_extraInit) { s_extraInit = true; LoadBugExtras(); LoadAuras(); LoadSpawnRules(); LoadHookCfg(); InstallSpecialRangedHook(); InstallBlobProbe(); InstallLevelEndHooks(); InstallAttackHook(); InstallSpawnHook(); InstallTickHooks(); }
    if (g_lifesteal > 0.001f && g_dmgAccum > 0.5f && g_foundCount > 0)
    {
        float heal = g_dmgAccum * g_lifesteal;
        if (heal > 400.0f) heal = 400.0f;
        int n = 0;
        for (int i = 0; i < g_foundCount; ++i)
        {
            BYTE* u = (BYTE*)g_found[i];
            if ((int)*(int*)(u + 0x438) != 0) continue;      // 只治疗我方
            float hp = *(float*)(u + 0x440), mx = *(float*)(u + 0x3EC);
            if (hp <= 0.0f || hp >= mx) continue;
            float v = hp + heal / 4.0f;
            if (v > mx) v = mx;
            *(float*)(u + 0x440) = v;
            ++n;
        }
        if (n > 0)
        {
            g_dmgAccum = 0.0f;              // 治疗成功才清零
            Log("[lifesteal] +%.1f x%d units", heal / 4.0f, n);
        }
        else if (g_dmgAccum > 2000.0f)
        {
            g_dmgAccum = 2000.0f;           // 没人可治，封顶
        }
    }
    UpdateMouse();
    DrawCheatPanel(dev, (int)vp.Width, (int)vp.Height);

    if (g_consoleOpen && g_vs && g_ps)
    {
        const int LINE = 34;
        const int LINES = 10;
        int ch = LINE * LINES + 54;          // 标题栏 30 + 输入行

        // 固定宽度小窗，不再是整屏宽
        int cw = 760;
        if (cw > (int)vp.Width - 40) cw = (int)vp.Width - 40;
        if (cw < 320) cw = 320;
        int cx = ((int)vp.Width - cw) / 2 + g_consoleOffX;
        int cy = (int)vp.Height - ch - 16 + g_consoleOffY;
        ClampPanel((int)vp.Width, (int)vp.Height, &cx, &cy, cw, ch);
        g_consoleX = cx; g_consoleY = cy; g_consoleW = cw; g_consoleH = ch;

        dev->SetVertexShader(nullptr);
        dev->SetPixelShader(nullptr);
        dev->SetTexture(0, nullptr);
        dev->SetFVF(OV_FVF);
        dev->SetRenderState(D3DRS_ALPHABLENDENABLE, TRUE);
        dev->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
        dev->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
        DrawBox(dev, cx, cy, cw, ch, 0xD8101218);          // 底板
        DrawBox(dev, cx, cy, cw, 30, 0xFF1E2430);          // 标题栏
        // 边框（四条细线）
        DrawBox(dev, cx, cy, cw, 2, 0xFF3A4A66);
        DrawBox(dev, cx, cy + ch - 2, cw, 2, 0xFF3A4A66);
        DrawBox(dev, cx, cy, 2, ch, 0xFF3A4A66);
        DrawBox(dev, cx + cw - 2, cy, 2, ch, 0xFF3A4A66);

        dev->SetVertexShader(g_vs);
        dev->SetPixelShader(g_ps);
        dev->SetVertexShaderConstantF(0, c0, 1);
        dev->SetVertexShaderConstantF(1, c1, 1);
        dev->SetPixelShaderConstantF(2, c2, 1);
        dev->SetTexture(0, g_fontTex);

        DrawStr(dev, cx + 12, cy + 6, "CONSOLE   F4   [drag title bar]", 0xFF66FF88);

        int y = cy + 38;
        int first = g_logCount > LINES ? g_logCount - LINES : 0;
        for (int i = first; i < g_logCount; ++i)
        {
            DrawStr(dev, cx + 12, y, g_log[i], 0xFFCCEECC);
            y += LINE;
        }

        char line[160];
        sprintf_s(line, "> %s_", g_input);
        DrawStr(dev, cx + 12, cy + ch - LINE - 6, line, 0xFFFFFF66);

        dev->SetTexture(0, nullptr);
    }

    // 还原
    dev->SetVertexShader(oVs); if (oVs) oVs->Release();
    dev->SetPixelShader(oPs);  if (oPs) oPs->Release();
    dev->SetTexture(0, oTex);  if (oTex) oTex->Release();
    dev->SetRenderState(D3DRS_ALPHABLENDENABLE, sBlend);
    dev->SetRenderState(D3DRS_SRCBLEND, sSrc);
    dev->SetRenderState(D3DRS_DESTBLEND, sDst);
    dev->SetRenderState(D3DRS_ZENABLE, sZ);
    dev->SetRenderState(D3DRS_LIGHTING, sLight);
    dev->SetRenderState(D3DRS_CULLMODE, sCull);
    dev->SetRenderState(D3DRS_COLORVERTEX, sCv);
}


static void FlushGPU(IDirect3DDevice9* dev)
{
    IDirect3DQuery9* q = nullptr;
    if (SUCCEEDED(dev->CreateQuery(D3DQUERYTYPE_EVENT, &q)) && q)
    {
        q->Issue(D3DISSUE_END);
        while (q->GetData(nullptr, 0, D3DGETDATA_FLUSH) == S_FALSE) Sleep(0);
        q->Release();
    }
    else
    {
        dev->EndScene();     // 退化方案
    }
}

// ---------------------------------------------------------------- 截图
static void TakeScreenshot(IDirect3DDevice9* dev, const char* path)
{
    FlushGPU(dev);

    IDirect3DSurface9* bb = nullptr;
    if (FAILED(dev->GetBackBuffer(0, 0, D3DBACKBUFFER_TYPE_MONO, &bb)) || !bb) return;

    D3DSURFACE_DESC d; bb->GetDesc(&d);
    IDirect3DSurface9* sys = nullptr;
    if (FAILED(dev->CreateOffscreenPlainSurface(d.Width, d.Height, d.Format, D3DPOOL_SYSTEMMEM, &sys, nullptr)))
    { bb->Release(); return; }

    HRESULT hr = dev->GetRenderTargetData(bb, sys);
    if (SUCCEEDED(hr))
    {
        D3DLOCKED_RECT lr;
        if (SUCCEEDED(sys->LockRect(&lr, nullptr, D3DLOCK_READONLY)))
        {
            bool ok = SaveBmp(path, lr.pBits, (int)d.Width, (int)d.Height, lr.Pitch);
            sprintf_s(g_msg, "shot %s", ok ? "ok" : "failed");
            Log("[shot] saved=%d %ux%u", ok ? 1 : 0, d.Width, d.Height);
            sys->UnlockRect();
        }
    }
    else Log("[shot] GetRenderTargetData hr=0x%08X", (unsigned)hr);

    sys->Release();
    bb->Release();
}

// ---------------------------------------------------------------- 热键
static void HandleKeys()
{
    if (GetAsyncKeyState(VK_F1) & 1) g_overlay = !g_overlay;

    if (GetAsyncKeyState(VK_F2) & 1)
    {
        DWORD old = 0;
        if (VirtualProtect((void*)DEMO_ADDR, 4, PAGE_EXECUTE_READWRITE, &old))
        {
            *(DWORD*)DEMO_ADDR = DEMO_MAGIC;
            g_readBack = *(DWORD*)DEMO_ADDR;
            g_wrote = (g_readBack == DEMO_MAGIC);
            VirtualProtect((void*)DEMO_ADDR, 4, old, &old);
        }
        Log("[key] F2 wrote=%d", g_wrote ? 1 : 0);
    }

    if (GetAsyncKeyState(VK_F3) & 1)
    {
        g_dmgMode = (g_dmgMode + 1) & 3;
        g_dmgMul = DMG_MODES[g_dmgMode];
        Log("[key] F3 damage mode=%d mul=%.2f", g_dmgMode, g_dmgMul);
    }

    if (GetAsyncKeyState(VK_F12) & 1) g_wantShot = true;
}

// ---------------------------------------------------------------- 钩子
static HRESULT WINAPI Hook_EndScene(IDirect3DDevice9* dev)
{
    ++g_frames;
    if (g_frames <= 3) Log("[d3d9] EndScene #%llu dev=%p", g_frames, dev);
    HandleKeys();
    ConsoleUpdate();
    EnsureReady(dev);
    DrawOverlay(dev);

    if (g_autoRevive >= 0 && (g_frames % 5) == 0)
    {
        int revived = AutoReviveTick();
        if (revived > 0) Log("[auto] revived %d units", revived);
    }

    if (g_wantShot)
    {
        g_wantShot = false;
        TakeScreenshot(dev, "hook_shot.bmp");
    }

    if (g_origEndScene == (PFN_ENDSCENE)&Hook_EndScene)
    {
        // 绝不应该发生；发生了就直接返回，避免递归爆栈
        Log("[hook] WARNING: g_origEndScene self-referenced!");
        return D3D_OK;
    }
    return g_origEndScene(dev);
}

typedef HRESULT(WINAPI* PFN_RESET)(IDirect3DDevice9*, D3DPRESENT_PARAMETERS*);
static PFN_RESET g_origReset = nullptr;

static HRESULT WINAPI Hook_Reset(IDirect3DDevice9* dev, D3DPRESENT_PARAMETERS* pp)
{
    bool blConv = ConvertPresentParams(pp);
    HRESULT hr = g_origReset ? g_origReset(dev, pp) : E_FAIL;
    Log("[d3d9] Reset -> hr=0x%08X (convert=%d)", (unsigned)hr, (int)blConv);
    if (SUCCEEDED(hr) && blConv) MakeWindowBorderless();
    return hr;
}

static HRESULT WINAPI Hook_CreateDevice(IDirect3D9* self, UINT adapter, UINT type, HWND hwnd,
                                        DWORD flags, D3DPRESENT_PARAMETERS* pp, IDirect3DDevice9** out)
{
    if (pp)
        Log("[d3d9] CreateDevice windowed=%d %ux%u fmt=%d msaa=%d swap=%d flags=0x%08X",
            pp->Windowed, pp->BackBufferWidth, pp->BackBufferHeight,
            (int)pp->BackBufferFormat, (int)pp->MultiSampleType, (int)pp->SwapEffect, flags);
    bool blConv = ConvertPresentParams(pp);
    HRESULT hr = g_origCreateDevice(self, adapter, type, hwnd, flags, pp, out);
    Log("[d3d9] CreateDevice -> hr=0x%08X", (unsigned)hr);
    if (SUCCEEDED(hr) && blConv) MakeWindowBorderless();
    if (SUCCEEDED(hr) && out && *out)
    {
        g_dev = *out;
        void** vt = vtable(g_dev);
        if (vt[44] != (void*)Hook_SetTransform)
        {
            void* oldT = nullptr;
            PatchPointer(&vt[44], (void*)Hook_SetTransform, &oldT);
            if (oldT) g_origSetTransform = (PFN_SETTRANSFORM)oldT;
            Log("[hook] SetTransform hooked, orig=%p", oldT);
        }
        if (vt[14] != (void*)Hook_Reset)
        {
            void* oldR = nullptr;
            PatchPointer(&vt[14], (void*)Hook_Reset, &oldR);
            if (oldR) g_origReset = (PFN_RESET)oldR;
            Log("[hook] Device9::Reset hooked, orig=%p", oldR);
        }
        // 只在“还没被我们替换”时才挂钩，否则会把 g_origEndScene 指成自己 → 无限递归
        if (vt[42] != (void*)Hook_EndScene)
        {
            void* old = nullptr;
            PatchPointer(&vt[42], (void*)Hook_EndScene, &old);
            g_origEndScene = (PFN_ENDSCENE)old;
            Log("[hook] EndScene hooked, device=%p orig=%p", g_dev, old);
            InstallDrawSlotProbe();
            InstallFontProbe();
        }
        else
        {
            Log("[hook] EndScene already hooked, skip (device=%p)", g_dev);
        }
        InstallDrawProbe();
    }
    return hr;
}

static void HookD3D9(IDirect3D9* d3d9)
{
    if (!d3d9) return;
    void** vt = vtable(d3d9);
    if (vt[16] == (void*)Hook_CreateDevice)
    {
        Log("[hook] CreateDevice already hooked, skip");
        return;
    }
    void* old = nullptr;
    PatchPointer(&vt[16], (void*)Hook_CreateDevice, &old);
    if (old) g_origCreateDevice = (PFN_CREATEDEVICE)old;
    Log("[hook] CreateDevice hooked, orig=%p", old);
}


// ---------------------------------------------------------------- 内联钩子
// 目标 FUN_004a71c0（弹丸生成）入口：
//   6A FF            push -1
//   68 7B 88 4C 00   push 0x4C887B     ← 共 7 字节，无相对寻址，可安全搬移

extern "C" __declspec(naked) void Hook_Projectile()
{
    __asm
    {
        inc dword ptr [g_projCalls]
        jmp dword ptr [g_projTramp]
    }
}

static bool InstallInlineHook(DWORD target, int copyLen, void* hookFn, void** trampOut)
{
    BYTE* tramp = (BYTE*)VirtualAlloc(nullptr, 64, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
    if (!tramp) { Log("[hook] VirtualAlloc failed"); return false; }

    memcpy(tramp, (void*)target, copyLen);

    // 跳回原函数 target+copyLen：mov eax, dest / jmp eax
    tramp[copyLen] = 0xB8;
    *(DWORD*)(tramp + copyLen + 1) = target + copyLen;
    tramp[copyLen + 5] = 0xFF;
    tramp[copyLen + 6] = 0xE0;                 // jmp eax

    *trampOut = tramp;

    // 打补丁：jmp hookFn + NOP 填充
    DWORD old = 0;
    if (!VirtualProtect((void*)target, copyLen, PAGE_EXECUTE_READWRITE, &old))
    { Log("[hook] VirtualProtect failed"); return false; }

    BYTE* p = (BYTE*)target;
    p[0] = 0xE9;
    *(DWORD*)(p + 1) = (DWORD)hookFn - (target + 5);
    for (int i = 5; i < copyLen; ++i) p[i] = 0x90;

    VirtualProtect((void*)target, copyLen, old, &old);
    FlushInstructionCache(GetCurrentProcess(), (void*)target, copyLen);
    Log("[hook] inline hook installed at 0x%08X (copy %d, tramp=%p)", target, copyLen, tramp);
    return true;
}


// ---------------------------------------------------------------- 伤害钩子
// 目标 FUN_004a69e0(float damage, ...)，EDI = 受伤单位
// 入口：8B 87 44 04 00 00   mov eax, [edi+0x444]   （6 字节）
extern "C" __declspec(naked) void Hook_Damage()
{
    __asm
    {
        inc dword ptr [g_dmgCalls]

        mov  dword ptr [g_damageTarget], edi

        ; 伤害 = 原值 * g_dmgMul，再按攻击者类型判定暴击
        sub  esp, 8
        movss xmm0, dword ptr [esp + 12]
        mulss xmm0, dword ptr [g_dmgMul]
        movss dword ptr [esp], xmm0
        push ecx
        push edx
        lea  eax, [esp + 8]      ; 指向参数槽 [esp+8]（两次 push 后）
        push eax
        mov  dword ptr [g_curTarget], edi
        call C_OnDamage
        add  esp, 4
        pop  edx
        pop  ecx
        movss xmm0, dword ptr [esp]
        movss dword ptr [esp + 12], xmm0
        add  esp, 8

        ; 若目标是敌方（+0x438 != 0），累计伤害用于吸血
        cmp  dword ptr [edi + 0x438], 0
        je   no_accum
        movss xmm0, dword ptr [esp + 4]
        movss xmm1, dword ptr [g_dmgAccum]
        addss xmm1, xmm0
        movss dword ptr [g_dmgAccum], xmm1
    no_accum:

        ; 采集受伤单位（EDI = 目标），HP 在 +0x440，最大 HP 在 +0x3EC
        mov eax, dword ptr [g_unitSlot]
        and eax, 5
        mov ecx, dword ptr [g_unitPtr + eax*4]
        mov ecx, edi
        mov dword ptr [g_unitPtr + eax*4], ecx
        movss xmm1, dword ptr [edi + 0x440]
        movss dword ptr [g_unitHp + eax*4], xmm1
        movss xmm1, dword ptr [edi + 0x3EC]
        movss dword ptr [g_unitMaxHp + eax*4], xmm1
        inc dword ptr [g_unitSlot]

        jmp dword ptr [g_dmgTramp]
    }
}




// ---------------------------------------------------------------- 指针引用扫描
#define MAX_REFS 24
static DWORD g_refs[MAX_REFS] = { 0 };
static int   g_refCount = 0;

static void CmdRefs(DWORD target)
{
    g_refCount = 0;

    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  ((mbi.Protect & PAGE_READWRITE) || (mbi.Protect & PAGE_WRITECOPY));

        if (ok && size <= 64u * 1024 * 1024)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                if (*(DWORD*)q == target)
                {
                    if (g_refCount < MAX_REFS) g_refs[g_refCount++] = (DWORD)q;
                    else return;
                }
            }
        }
        addr = base + size;
    }
}

static void ListRefs(DWORD target)
{
    ConPrint("refs to %08X : %d", target, g_refCount);
    for (int i = 0; i < g_refCount && i < 5; ++i)
    {
        DWORD at = g_refs[i];
        // 打印前后各 4 个 DWORD，便于判断是不是数组
        DWORD prev = 0, next = 0;
        if (ReadablePtr((void*)(at - 4))) prev = *(DWORD*)(at - 4);
        if (ReadablePtr((void*)(at + 4))) next = *(DWORD*)(at + 4);
        ConPrint("  @%08X  prev=%08X next=%08X", at, prev, next);
    }
}


// ---------------------------------------------------------------- 内存查看
static void CmdDump(DWORD addr, int words)
{
    if (words <= 0) words = 12;
    if (words > 16) words = 16;
    ConPrint("dump %08X (%d)", addr, words);
    for (int i = 0; i < words; ++i)
    {
        DWORD a = addr + i * 4;
        if (!ReadablePtr((void*)a)) { ConPrint("  %08X: ??", a); continue; }
        ConPrint("  %08X: %08X", a, *(DWORD*)a);
    }
}

// 把 addr 当作 {begin, end, capacity} 向量头解析
static void CmdVec(DWORD addr)
{
    if (!ReadablePtr((void*)(addr + 8))) { ConPrint("vec %08X: unreadable", addr); return; }
    DWORD begin = *(DWORD*)addr;
    DWORD end   = *(DWORD*)(addr + 4);
    DWORD cap   = *(DWORD*)(addr + 8);
    if (begin && end && end >= begin && (end - begin) <= 4096 && (end - begin) % 4 == 0)
    {
        int n = (int)((end - begin) / 4);
        ConPrint("vec %08X: begin=%08X end=%08X cap=%08X n=%d", addr, begin, end, cap, n);
        for (int i = 0; i < n && i < 4; ++i)
        {
            DWORD val = 0;
            if (ReadablePtr((void*)(begin + i * 4))) val = *(DWORD*)(begin + i * 4);
            ConPrint("   [%d] %08X", i, val);
        }
    }
    else
    {
        ConPrint("vec %08X: not a vector (b=%08X e=%08X c=%08X)", addr, begin, end, cap);
    }
}


// ---------------------------------------------------------------- 单位快照
static DWORD Rd(DWORD base, int off, DWORD dflt)
{
    DWORD addr = base + off;
    if (!ReadablePtr((void*)addr)) return dflt;
    return *(DWORD*)addr;
}

static float Rf(DWORD base, int off, float dflt)
{
    DWORD v = Rd(base, off, 0);
    float f = *(float*)&v;
    if (!(f > -1e9f && f < 1e9f)) return dflt;
    return f;
}

static void CmdSnap(DWORD a)
{
    if (!a || !ReadablePtr((void*)a)) { ConPrint("snap: bad addr"); return; }

    const char* name = "?";
    DWORD np = Rd(a, 0x3DC, 0);
    if (np && ReadablePtr((void*)np)) name = (const char*)np;

    ConPrint("snap %08X %s", a, name);
    ConPrint(" state=%d side=%d fly=%d 4B0=%d",
             (int)Rd(a, 0x444, 0xFFFFFFFF), (int)Rd(a, 0x438, -1),
             (int)(char)Rd(a, 0x4B0, 0), (int)Rd(a, 0x560, 0));
    ConPrint(" hp=%.0f/%.0f 49C=%.2f",
             Rf(a, 0x440, -1), Rf(a, 0x3EC, -1), Rf(a, 0x49C, -1));
    ConPrint(" pos %.0f %.0f %.0f",
             Rf(a, 0x24C, 0), Rf(a, 0x250, 0), Rf(a, 0x254, 0));
    ConPrint(" ptr 3DC=%08X 3F8=%08X 4CC=%08X",
             Rd(a, 0x3DC, 0), Rd(a, 0x3F8, 0), Rd(a, 0x4CC, 0));
    ConPrint(" ptr 4D8=%08X 4DC=%08X 4E0=%08X",
             Rd(a, 0x4D8, 0), Rd(a, 0x4DC, 0), Rd(a, 0x4E0, 0));
    ConPrint(" d 4A0=%08X 4A4=%08X 4A8=%08X",
             Rd(a, 0x4A0, 0), Rd(a, 0x4A4, 0), Rd(a, 0x4A8, 0));
}


// ---------------------------------------------------------------- 解释器定位
static const DWORD VT_INTERP = 0x4E2B40;
static const DWORD VT_COMMAND = 0x4E2B08;
static const DWORD VT_GAME = 0x4E1F90;
static const DWORD VT_GAMEWORLD = 0x4E207C;

static DWORD FindByVtable(DWORD vtable, DWORD* out, int maxOut)
{
    int n = 0;
    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY)) &&
                  size <= 32u * 1024 * 1024;
        if (ok)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                if (q >= (BYTE*)0x01000000 && *(DWORD*)q == vtable)   // 跳过栈/低地址
                {
                    if (n < maxOut) out[n] = (DWORD)q;
                    if (++n >= maxOut) return n;
                }
            }
        }
        addr = base + size;
    }
    return n;
}

static void CmdInterp()
{
    DWORD found[16];
    int n = FindByVtable(VT_INTERP, found, 16);
    ConPrint("cInterpreter found: %d", n);
    if (n == 0) return;

    DWORD a = found[0];
    g_interpObj = a;
    ConPrint("interp @ %08X (cached)", a);
    for (int off = 0x18; off <= 0x94; off += 4)
    {
        DWORD v = Rd(a, off, 0);
        ConPrint("  +%02X = %08X", off, v);
    }

    DWORD cmds[16];
    int nc = FindByVtable(VT_COMMAND, cmds, 16);
    ConPrint("cCommand objects: %d (first %08X)", nc, nc ? cmds[0] : 0);

    DWORD g[4];
    int ng = FindByVtable(VT_GAME, g, 4);
    ConPrint("cGame: %d (first %08X)", ng, ng ? g[0] : 0);
    int nw = FindByVtable(VT_GAMEWORLD, g, 4);
    ConPrint("cGameWorld: %d (first %08X)", nw, nw ? g[0] : 0);
}


// ---------------------------------------------------------------- 阵营/血量
static void CmdSides()
{
    ConPrint("units: %d   (438 = side, 0=mine 1=enemy)", g_foundCount);
    int shown = 0;
    for (int i = 0; i < g_foundCount && shown < 6; ++i, ++shown)
    {
        BYTE* p = (BYTE*)g_found[i];
        DWORD np = *(DWORD*)(p + 0x3DC);
        const char* nm = ReadablePtr((void*)np) ? (const char*)np : "?";
        ConPrint("  %08X %-14s 438=%d hp=%.0f/%.0f",
                 g_found[i], nm, (int)*(int*)(p + 0x438),
                 *(float*)(p + 0x440), *(float*)(p + 0x3EC));
    }
}

static void CmdSetMax(float v, int side)
{
    int n = 0;
    for (int i = 0; i < g_foundCount; ++i)
    {
        BYTE* p = (BYTE*)g_found[i];
        if (side >= 0 && (int)*(int*)(p + 0x438) != side) continue;
        *(float*)(p + 0x3EC) = v;      // 最大 HP
        if (*(float*)(p + 0x440) > v) *(float*)(p + 0x440) = v;
        ++n;
    }
    ConPrint("setmax %.0f on %d units (side=%d)", v, n, side);
}

static void CmdKillSide(int side)
{
    int n = 0;
    for (int i = 0; i < g_foundCount; ++i)
    {
        BYTE* p = (BYTE*)g_found[i];
        if (side >= 0 && (int)*(int*)(p + 0x438) != side) continue;
        *(float*)(p + 0x440) = 0.0f;
        ++n;
    }
    ConPrint("killed %d units (side=%d)", n, side);
}


// ---------------------------------------------------------------- 数值扫描（类 Cheat Engine）
static float g_valTarget = 0.0f;
static bool  g_valIsFloat = true;

static bool SameVal(BYTE* p)
{
    if (g_valIsFloat)
    {
        float f = *(float*)p;
        return fabsf(f - g_valTarget) < 0.01f;
    }
    int v = *(int*)p;
    return (float)v == g_valTarget;
}

static void ValScan(float target, bool asFloat)
{
    g_valTarget = target;
    g_valIsFloat = asFloat;
    g_valCount = 0;

    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY)) &&
                  size <= 32u * 1024 * 1024;
        if (ok)
        {
            for (BYTE* q = base; q + 4 <= base + size; q += 4)
            {
                if ((DWORD)q >= 0x01000000 && SameVal(q))
                {
                    if (g_valCount < MAX_VAL) g_valCand[g_valCount++] = (DWORD)q;
                    else { addr = maxAddr; break; }
                }
            }
        }
        addr = base + size;
    }
}

static void ValRefine(float target, bool asFloat)
{
    g_valTarget = target;
    g_valIsFloat = asFloat;
    int keep = 0;
    for (int i = 0; i < g_valCount; ++i)
    {
        BYTE* p = (BYTE*)g_valCand[i];
        if (g_valCand[i] < 0x01000000) continue;
        if (ReadablePtr(p) && SameVal(p)) g_valCand[keep++] = g_valCand[i];
    }
    g_valCount = keep;
}

static void ValWrite(float v, bool asFloat)
{
    int n = 0;
    for (int i = 0; i < g_valCount; ++i)
    {
        BYTE* p = (BYTE*)g_valCand[i];
        if (!ReadablePtr(p)) continue;
        if (asFloat) *(float*)p = v;
        else *(int*)p = (int)v;
        ++n;
    }
    ConPrint("wrote %.2f to %d addrs", v, n);
}

static void ValList()
{
    ConPrint("candidates: %d (target %.2f %s)", g_valCount, g_valTarget,
             g_valIsFloat ? "float" : "int");
    for (int i = 0; i < g_valCount && i < 5; ++i)
    {
        BYTE* p = (BYTE*)g_valCand[i];
        ConPrint("  %08X = %.2f", g_valCand[i], g_valIsFloat ? *(float*)p : (float)*(int*)p);
    }
}


// ---------------------------------------------------------------- 游戏加速
static BOOL (WINAPI* g_realQPC)(LARGE_INTEGER*) = nullptr;
static LARGE_INTEGER g_realBase = { 0 };
static double g_virtBase = 0.0;
static bool   g_qpcInited = false;
static CRITICAL_SECTION g_qpcLock;
static bool   g_qpcLockReady = false;

static double VirtualNow()
{
    if (!g_realQPC) return 0.0;
    LARGE_INTEGER now;
    g_realQPC(&now);
    if (!g_qpcInited)
    {
        g_qpcInited = true;
        g_realBase = now;
        g_virtBase = (double)now.QuadPart;
        return g_virtBase;
    }
    double dt = (double)(now.QuadPart - g_realBase.QuadPart);
    return g_virtBase + dt * (double)g_speed;
}

static void RebaseSpeed(float newSpeed)
{
    if (g_qpcLockReady) EnterCriticalSection(&g_qpcLock);
    if (g_realQPC)
    {
        LARGE_INTEGER now;
        g_realQPC(&now);
        if (!g_qpcInited)
        {
            g_qpcInited = true;
            g_realBase = now;
            g_virtBase = (double)now.QuadPart;
        }
        else
        {
            double dt = (double)(now.QuadPart - g_realBase.QuadPart);
            g_virtBase += dt * (double)g_speed;
            g_realBase = now;
        }
    }
    g_speed = newSpeed;
    RebaseTick();
    if (g_qpcLockReady) LeaveCriticalSection(&g_qpcLock);
}

static BOOL WINAPI Hook_QPC(LARGE_INTEGER* out)
{
    if (!out) return FALSE;
    if (!g_realQPC) { out->QuadPart = 0; return TRUE; }
    if (g_qpcLockReady) EnterCriticalSection(&g_qpcLock);
    double v = VirtualNow();
    if (g_qpcLockReady) LeaveCriticalSection(&g_qpcLock);
    out->QuadPart = (LONGLONG)v;
    return TRUE;
}


static bool PatchIAT(const char* funcName, void* newFn, void** oldFn)
{
    BYTE* base = (BYTE*)GetModuleHandleA(nullptr);
    if (!base) return false;

    IMAGE_DOS_HEADER* dos = (IMAGE_DOS_HEADER*)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return false;
    IMAGE_NT_HEADERS* nt = (IMAGE_NT_HEADERS*)(base + dos->e_lfanew);
    if (nt->Signature != IMAGE_NT_SIGNATURE) return false;

    DWORD impRva = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT].VirtualAddress;
    if (!impRva) return false;

    IMAGE_IMPORT_DESCRIPTOR* desc = (IMAGE_IMPORT_DESCRIPTOR*)(base + impRva);
    for (; desc->Name; ++desc)
    {
        IMAGE_THUNK_DATA* thunk = (IMAGE_THUNK_DATA*)(base + desc->FirstThunk);
        IMAGE_THUNK_DATA* orig = desc->OriginalFirstThunk
            ? (IMAGE_THUNK_DATA*)(base + desc->OriginalFirstThunk) : thunk;
        for (; orig->u1.AddressOfData; ++orig, ++thunk)
        {
            if (orig->u1.Ordinal & IMAGE_ORDINAL_FLAG) continue;
            IMAGE_IMPORT_BY_NAME* btn =
                (IMAGE_IMPORT_BY_NAME*)(base + orig->u1.AddressOfData);
            if (strcmp((const char*)btn->Name, funcName) != 0) continue;

            DWORD old = 0;
            if (!VirtualProtect(&thunk->u1.Function, sizeof(void*), PAGE_EXECUTE_READWRITE, &old))
                return false;
            if (oldFn) *oldFn = (void*)thunk->u1.Function;
            thunk->u1.Function = (ULONG_PTR)newFn;
            VirtualProtect(&thunk->u1.Function, sizeof(void*), old, &old);
            return true;
        }
    }
    return false;
}

static void InstallSpeedHook()
{
    if (g_realQPC) return;
    void* old = nullptr;
    if (!g_qpcLockReady)
    {
        InitializeCriticalSection(&g_qpcLock);
        g_qpcLockReady = true;
    }
    InstallTickHook();
    if (PatchIAT("QueryPerformanceCounter", (void*)Hook_QPC, &old))
    {
        g_realQPC = (BOOL(WINAPI*)(LARGE_INTEGER*))old;
        Log("[speed] QPC hooked, real=%p", old);
    }
    else
    {
        Log("[speed] QPC IAT patch failed");
    }
}


// ---------------------------------------------------------------- 复活（复用死亡单位槽位）
static int CmdRevive(int side, float hpOverride)
{
    int n = 0;
    for (int i = 0; i < g_foundCount; ++i)
    {
        BYTE* p = (BYTE*)g_found[i];
        if (side >= 0 && (int)*(int*)(p + 0x438) != side) continue;

        int   state = *(int*)(p + 0x444);
        float hp    = *(float*)(p + 0x440);
        float maxHp = *(float*)(p + 0x3EC);
        if (state != 8 && hp > 0.0f) continue;      // 只处理“死的”

        if (hpOverride > 0.0f) maxHp = hpOverride;
        *(float*)(p + 0x3EC) = maxHp;
        *(float*)(p + 0x440) = maxHp;
        *(int*)(p + 0x444)   = 4;                    // 正常状态
        *(float*)(p + 0x49C) = 0.0f;                 // 受击计时清零
        *(char*)(p + 0x4B0)  = 0;
        ++n;
    }
    return n;
}

// 统计死亡单位数量
static int CountDead(int side)
{
    int n = 0;
    for (int i = 0; i < g_foundCount; ++i)
    {
        BYTE* p = (BYTE*)g_found[i];
        if (side >= 0 && (int)*(int*)(p + 0x438) != side) continue;
        if (*(int*)(p + 0x444) == 8 || *(float*)(p + 0x440) <= 0.0f) ++n;
    }
    return n;
}


// ---------------------------------------------------------------- 自动复活
static int AutoReviveTick()
{
    if (g_autoRevive < 0 || g_foundCount == 0) return 0;
    int n = 0;
    for (int i = 0; i < g_foundCount; ++i)
    {
        BYTE* p = (BYTE*)g_found[i];
        if (!ReadablePtr(p + 0x444)) continue;
        if ((int)*(int*)(p + 0x438) != g_autoRevive) continue;

        int   state = *(int*)(p + 0x444);
        float hp    = *(float*)(p + 0x440);
        if (state != 8 && hp > 0.0f) continue;

        float maxHp = *(float*)(p + 0x3EC);
        if (maxHp <= 0.0f) maxHp = 100.0f;
        *(float*)(p + 0x440) = maxHp;
        *(int*)(p + 0x444)   = 4;
        *(float*)(p + 0x49C) = 0.0f;
        ++n;
    }
    return n;
}

// ---------------------------------------------------------------- 控制台
static void ConPrint(const char* fmt, ...)
{
    char buf[96];
    va_list ap; va_start(ap, fmt);
    vsnprintf_s(buf, sizeof(buf), _TRUNCATE, fmt, ap);
    va_end(ap);

    if (g_logCount < 16) { strcpy_s(g_log[g_logCount], buf); ++g_logCount; }
    else
    {
        for (int i = 1; i < 16; ++i) strcpy_s(g_log[i - 1], g_log[i]);
        strcpy_s(g_log[15], buf);
    }
    Log("[console] %s", buf);
}

// ---------------------------------------------------------------- 单位扫描
#define MAX_FOUND 64

struct ScanCtx { int hits; };

static bool ReadablePtr(const void* p)
{
    MEMORY_BASIC_INFORMATION mbi;
    if (!p) return false;
    if (VirtualQuery(p, &mbi, sizeof(mbi)) != sizeof(mbi)) return false;
    if (mbi.State != MEM_COMMIT) return false;
    if (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) return false;
    return true;
}

static const char* g_knownBugs[] = {
    "ant", "bee", "beetlehero", "beetlehero_tick", "bigbangbug", "bomberbee",
    "caterpillar", "giantwaterbeetle", "jingying1", "littlebeetle", "luzhang", "militant",
    "poisonpillar", "rhinobeetle", "spider", "stagbeetle", "stinkbug", "tick",
    "toxicbug", "toxichero", "toxichero_tick", "wasp", "wasphero", "wasphero_tick",
    "waterbeetle", "wildbee", "BY",
    nullptr };

// vtable 必须在主模块的代码/只读区内
static bool VtableLooksRight(DWORD vt)
{
    if (vt < 0x400000 || vt > 0x5D6000) return false;
    return ReadablePtr((void*)vt);
}

static bool NameIsKnownBug(const char* nm)
{
    if (!nm) return false;
    for (int i = 0; g_knownBugs[i]; ++i)
    {
        const char* a = nm;
        const char* b = g_knownBugs[i];
        while (*a && *b && *a == *b) { ++a; ++b; }
        if (*a == 0 && *b == 0) return true;
    }
    return false;
}

// 单位对象特征：+0x3DC 类型名指针、+0x3EC 最大HP、+0x440 当前HP、+0x444 状态
static bool LooksLikeUnit(BYTE* p)
{
    // 先做便宜的数值判断，最后再校验指针（VirtualQuery 很慢）
    float maxHp0 = *(float*)(p + 0x3EC);
    float hp0    = *(float*)(p + 0x440);
    int   st0    = *(int*)(p + 0x444);
    if (!(maxHp0 >= 1.0f && maxHp0 <= 200000.0f)) return false;
    if (!(hp0 >= 0.0f && hp0 <= maxHp0 * 1.5f)) return false;
    if (st0 < 0 || st0 > 0x40) return false;

    // vtable 必须指向主模块
    if (!VtableLooksRight(*(DWORD*)p)) return false;

    DWORD namePtr = *(DWORD*)(p + 0x3DC);
    if (namePtr < 0x10000 || namePtr > 0x7FFFFFFF) return false;
    if (!ReadablePtr((void*)namePtr)) return false;

    const char* nm = (const char*)namePtr;
    int len = 0;
    while (len < 32 && nm[len]) { if (nm[len] < 32 || nm[len] > 126) return false; ++len; }
    if (len < 2 || len > 24) return false;
    for (int k = 0; k < len; ++k)
    {
        char c = nm[k];
        bool okChar = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                      (c >= '0' && c <= '9') || c == '_';
        if (!okChar) return false;
    }
    if (!NameIsKnownBug(nm)) return false;

    return true;
}

static void ScanUnits()
{
    g_foundCount = 0;

    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;

    MEMORY_BASIC_INFORMATION mbi;
    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* base = (BYTE*)mbi.BaseAddress;
        SIZE_T size = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) &&
                  (mbi.Type == MEM_PRIVATE || mbi.Type == MEM_IMAGE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  ((mbi.Protect & PAGE_READWRITE) || (mbi.Protect & PAGE_WRITECOPY));

        if (ok && size <= 64u * 1024 * 1024)
        {
            // 只扫 RW 私有内存（单位对象都在堆上）
            if (mbi.Type == MEM_PRIVATE)
            {
                for (BYTE* q = base; q + 0x450 < base + size; q += 4)
                {
                    if (LooksLikeUnit(q))
                    {
                        if (g_foundCount < MAX_FOUND) g_found[g_foundCount++] = (DWORD)q;
                        else return;
                    }
                }
            }
        }
        addr = base + size;
    }
}

static void ListUnits()
{
    ConPrint("units found: %d", g_foundCount);
    int shown = 0;
    for (int i = 0; i < g_foundCount && shown < 5; ++i, ++shown)
    {
        BYTE* p = (BYTE*)g_found[i];
        const char* nm = (const char*)*(DWORD*)(p + 0x3DC);
        ConPrint("  %08X %s hp %.0f/%.0f", g_found[i], nm,
                 *(float*)(p + 0x440), *(float*)(p + 0x3EC));
    }
}


static void ConExec(const char* cmd)
{
    if (!cmd || !*cmd) return;

    char buf[96];
    strcpy_s(buf, cmd);

    // 全部转小写
    for (char* p = buf; *p; ++p) *p = (char)tolower((unsigned char)*p);

    if (strncmp(buf, "dmg ", 4) == 0)
    {
        float v = (float)atof(buf + 4);
        g_dmgMul = v;
        ConPrint("damage multiplier = %.2fx", v);
    }
    else if (strcmp(buf, "god") == 0)
    {
        g_dmgMul = 0.0f;
        ConPrint("god mode on (damage = 0)");
    }
    else if (strcmp(buf, "normal") == 0)
    {
        g_dmgMul = 1.0f;
        ConPrint("damage multiplier = 1.00x");
    }
    else if (strcmp(buf, "units") == 0)
    {
        ConPrint("recent damaged units:");
        for (int i = 0; i < UNIT_SLOTS; ++i)
        {
            if (!g_unitPtr[i]) continue;
            ConPrint("  #%d %08X hp %.0f/%.0f", i, g_unitPtr[i],
                     g_unitHp[i], g_unitMaxHp[i]);
        }
    }
    else if (strcmp(buf, "heal") == 0)
    {
        int n = 0;
        for (int i = 0; i < UNIT_SLOTS; ++i)
        {
            if (!g_unitPtr[i]) continue;
            float* hp = (float*)g_unitPtr[i];
            *(float*)((char*)hp + 0x440) = g_unitMaxHp[i];
            ++n;
        }
        ConPrint("healed %d units to max", n);
    }
    else if (strcmp(buf, "kill") == 0)
    {
        int n = 0;
        for (int i = 0; i < UNIT_SLOTS; ++i)
        {
            if (!g_unitPtr[i]) continue;
            *(float*)((char*)g_unitPtr[i] + 0x440) = 0.0f;
            ++n;
        }
        ConPrint("zeroed hp on %d units", n);
    }
    else if (strcmp(buf, "scan") == 0)
    {
        ScanUnits();
        ConPrint("scan done: %d units", g_foundCount);
    }
    else if (strncmp(buf, "panel ", 6) == 0)
    {
        UnitPanelSet(atoi(buf + 6) != 0);
        ConPrint("unit panel command sent");
    }
    else if (strncmp(buf, "borderless", 10) == 0)
    {
        if (buf[10] == 0) BorderlessSet(!g_borderless);
        else BorderlessSet(atoi(buf + 11) != 0);
    }
    else if (strncmp(buf, "keeprun", 7) == 0)
    {
        if (buf[7] == 0) KeepRunSet(!g_keepRunning);
        else KeepRunSet(atoi(buf + 8) != 0);
    }
    else if (strncmp(buf, "nbond ", 6) == 0)
    {
        CmdNBond((float)atof(buf + 6));
    }
    else if (strncmp(buf, "nset ", 5) == 0)
    {
        float v = (float)atof(buf + 5);
        if (g_nectarBound && ReadablePtr((void*)g_nectarBound))
        {
            *(float*)g_nectarBound = v;
            g_nBase = v;
            g_nSpent = 0.0f;
            ConPrint("nectar set to %.0f", v);
        }
        else ConPrint("nectar not bound");
    }
    else if (strcmp(buf, "npath") == 0)
    {
        CmdNPath();
    }
    else if (strncmp(buf, "nint ", 5) == 0)
    {
        ScanForIntAt184(atoi(buf + 5));
    }
    else if (strcmp(buf, "nvt") == 0)
    {
        CmdNVt();
    }
    else if (strcmp(buf, "nindex") == 0)
    {
        CmdNIndex();
    }
    else if (strncmp(buf, "nlog ", 5) == 0)
    {
        CmdNLog(atoi(buf + 5));
    }
    else if (strcmp(buf, "ntrap") == 0)
    {
        CmdNTrap();
    }
    else if (strncmp(buf, "ntest ", 6) == 0)
    {
        CmdNTest((DWORD)strtoul(buf + 6, nullptr, 16));
    }
    else if (strcmp(buf, "nectarnow") == 0)
    {
        float v = NectarNow();
        if (v < 0.0f) ConPrint("nectar: not bound (use nbond)");
        else ConPrint("nectar = %.0f @ %08X", v, g_nectarBound);
    }
    else if (strcmp(buf, "nsnap") == 0)
    {
        CmdNSnap();
    }
    else if (strcmp(buf, "ncheck") == 0)
    {
        CmdNCheck();
    }
    else if (strncmp(buf, "nfind ", 6) == 0)
    {
        CmdNFind((float)atof(buf + 6));
    }
    else if (strcmp(buf, "giface") == 0)
    {
        CmdGiface();
    }
    else if (strcmp(buf, "naddr") == 0)
    {
        CmdNectarAddr();
    }
    else if (strcmp(buf, "nectar") == 0)
    {
        CmdNectar();
    }
    else if (strcmp(buf, "bugtable") == 0)
    {
        CmdBugTable();
    }
    else if (strcmp(buf, "lanes") == 0)
    {
        CmdLanes();
    }
    else if (strcmp(buf, "laneclear") == 0)
    {
        CmdLaneClear();
    }
    else if (strcmp(buf, "spawnreload") == 0)
    {
        LoadProfileLocks();
        SortUnitsByLock();
        ConPrint("units reloaded");
    }
    else if (strncmp(buf, "spawn ", 6) == 0)
    {
        char nm[48] = { 0 };
        int count = 1, faction = 0, lane = 0;
        int got = sscanf_s(buf + 6, "%47s %d %d %d", nm, (unsigned)sizeof(nm),
                           &count, &faction, &lane);
        if (got < 1 || !nm[0])
        {
            ConPrint("usage: spawn <bug> [count] [side] [lane]");
        }
        else
        {
            if (count < 1) count = 1;
            if (count > 20) count = 20;
            if (lane < 0 || lane > 2) lane = 0;
            strcpy_s(g_pendName, nm);
            g_pendCount = count;
            g_pendFaction = faction;
            g_pendLane = lane;
            ConPrint("queued spawn %s x%d side=%d lane=%d (exec on next tick)",
                     nm, count, faction, lane);
        }
    }
    else if (strcmp(buf, "tickinfo") == 0)
    {
        ConPrint("tick=%u cobj=%u level=%08X pending=%d",
                 g_tickCount, g_cobjCount, g_levelObj, g_pendCount);
        const char* nm = (const char*)g_cobjName;
        if (nm && ReadablePtr((void*)nm))
        {
            char b[48] = { 0 };
            for (int k = 0; k < 40 && nm[k] >= 32 && nm[k] < 127; ++k) b[k] = nm[k];
            ConPrint("last create name: %s", b);
        }
    }
    else if (strcmp(buf, "spawninfo") == 0)
    {
        ConPrint("level=%08X tramp=%08X hooked=%d seen=%u",
                 g_levelObj, (DWORD)g_spawnTramp, (int)g_spawnHooked, g_spawnCalls);
        const char* nm = (const char*)g_spawnArgName;
        char shown[48] = "?";
        if (nm && ReadablePtr((void*)nm))
            for (int k = 0; k < 40 && nm[k]; ++k) { if (nm[k] < 32 || nm[k] > 126) break; shown[k] = nm[k]; }
        ConPrint("last call: name=%s faction=%d lane=%d", shown,
                 (int)g_spawnArgFaction, (int)g_spawnArgLane);
    }

    else if (strcmp(buf, "lasttype") == 0)
    {
        const char* t = (const char*)g_lastBugType;
        ConPrint("last created type: %s (calls %u)", t ? t : "?", g_newBugCalls);
    }
    else if (strncmp(buf, "refs ", 5) == 0)
    {
        DWORD target = (DWORD)strtoul(buf + 5, nullptr, 16);
        if (target == 0) { ConPrint("usage: refs <hexaddr>"); }
        else
        {
            CmdRefs(target);
            ListRefs(target);
        }
    }
    else if (strncmp(buf, "scanval ", 8) == 0)
    {
        float v = (float)atof(buf + 8);
        ValScan(v, true);
        ConPrint("scanval %.2f -> %d candidates", v, g_valCount);
    }
    else if (strncmp(buf, "scaninti ", 9) == 0)
    {
        float v = (float)atof(buf + 9);
        ValScan(v, false);
        ConPrint("scaninti %.0f -> %d candidates", v, g_valCount);
    }
    else if (strncmp(buf, "refineval ", 10) == 0)
    {
        float v = (float)atof(buf + 10);
        ValRefine(v, g_valIsFloat);
        ConPrint("refineval %.2f -> %d left", v, g_valCount);
    }
    else if (strncmp(buf, "writeval ", 9) == 0)
    {
        ValWrite((float)atof(buf + 9), g_valIsFloat);
    }
    else if (strcmp(buf, "listval") == 0)
    {
        ValList();
    }
    else if (strncmp(buf, "autorevive ", 11) == 0)
    {
        int side = atoi(buf + 11);
        if (side < 0) { g_autoRevive = -1; ConPrint("autorevive off"); }
        else
        {
            g_autoRevive = side;
            if (g_foundCount == 0) { ConPrint("scanning first..."); ScanUnits(); }
            ConPrint("autorevive ON side=%d (%d units cached)", side, g_foundCount);
        }
    }
    else if (strcmp(buf, "autorevive") == 0)
    {
        g_autoRevive = -1;
        ConPrint("autorevive off");
    }
    else if (strncmp(buf, "zero ", 5) == 0)
    {
        DWORD a = (DWORD)strtoul(buf + 5, nullptr, 16);
        if (a && ReadablePtr((void*)a))
        {
            *(float*)((BYTE*)a + 0x440) = 0.0f;
            *(int*)((BYTE*)a + 0x444) = 8;
            ConPrint("zeroed %08X", a);
        }
        else ConPrint("bad addr");
    }
    else if (strcmp(buf, "revive") == 0)
    {
        if (g_foundCount == 0) { ConPrint("(empty, rescanning...)"); ScanUnits(); }
        int dead = CountDead(-1);
        int n = CmdRevive(-1, 0.0f);
        ConPrint("revived %d / %d dead units", n, dead);
    }
    else if (strncmp(buf, "revive ", 7) == 0)
    {
        // revive <side> [hp]
        int side = atoi(buf + 7);
        const char* sp = strchr(buf + 7, ' ');
        float hp = sp ? (float)atof(sp + 1) : 0.0f;
        if (g_foundCount == 0) { ConPrint("(empty, rescanning...)"); ScanUnits(); }
        int n = CmdRevive(side, hp);
        ConPrint("revived %d units (side=%d hp=%.0f)", n, side, hp);
    }
    else if (strncmp(buf, "speed ", 6) == 0)
    {
        float v = (float)atof(buf + 6);
        if (v < 0.05f) v = 0.05f;
        if (v > 10.0f) v = 10.0f;
        RebaseSpeed(v);
        ConPrint("game speed = %.2fx", v);
    }
    else if (strncmp(buf, "mousehook ", 10) == 0)
    {
        g_mouseHookOn = atoi(buf + 10) != 0;
        if (g_mouseHookOn) InstallMouseHook();
        ConPrint("mousehook %s (patched=%d)", g_mouseHookOn ? "on" : "off", g_diHookCount);
    }
    else if (strncmp(buf, "mouseblock ", 11) == 0)
    {
        g_mouseBlock = atoi(buf + 11) != 0;
        ConPrint("mouseblock %s (hooks=%d)", g_mouseBlock ? "on" : "off", g_diHookCount);
    }
    else if (strcmp(buf, "extras") == 0)
    {
        ConPrint("extra types %d   crit %u   atk +%u/-%u",
                 g_extraCount, g_extraCritHits, g_atkFound, g_atkMiss);
        for (int i = 0; i < g_extraCount && i < 8; ++i)
            ConPrint("  %-16s crit=%.0f%% x%.1f ls=%.0f%% aura=%.0f",
                     g_extras[i].name, g_extras[i].crit, g_extras[i].critMult,
                     g_extras[i].lifesteal, g_extras[i].aura);
    }
    else if (strcmp(buf, "reload") == 0)
    {
        LoadBugExtras();
        ConPrint("reloaded %d types", g_extraCount);
    }
    else if (strncmp(buf, "crit ", 5) == 0)
    {
        float ch = (float)atof(buf + 5);
        const char* sp = strchr(buf + 5, ' ');
        float mul = sp ? (float)atof(sp + 1) : 2.0f;
        g_critChance = ch / 100.0f;
        g_critMult = (mul > 1.0f) ? mul : 2.0f;
        ConPrint("crit: %.0f%% x%.1f", ch, g_critMult);
    }
    else if (strncmp(buf, "lifesteal ", 10) == 0)
    {
        float pc = (float)atof(buf + 10);
        g_lifesteal = pc / 100.0f;
        ConPrint("lifesteal: %.0f%%", pc);
    }
    else if (strncmp(buf, "auravis", 7) == 0)
    {
        g_auraVis = (buf[7] != 0) ? (atoi(buf + 8) != 0) : !g_auraVis;
        ConPrint("aura visible: %s", g_auraVis ? "ON" : "OFF");
    }
    else if (strcmp(buf, "auraload") == 0)
    {
        LoadAuras();
        ConPrint("auras reloaded: %d", g_auraCount);
    }
    else if (strcmp(buf, "aura") == 0)
    {
        ConPrint("aura defs: %d  visible=%d  known=%d", g_auraCount,
                 (int)g_auraVis, g_knownCount);
        ConPrint("  ticks=%u  healed=%.1f  damaged=%.1f",
                 g_auraTicks, g_auraHeal, g_auraDmg);
        for (int i = 0; i < g_auraCount && i < 16; ++i)
            ConPrint("  %-16s type=%d r=%.0f v=%.1f %s", g_auras[i].unit,
                     g_auras[i].type, g_auras[i].radius, g_auras[i].value,
                     g_auras[i].percent ? "%" : "flat");
    }
    else if (strcmp(buf, "resetall") == 0)
    {
        RunAction(13);
        ConPrint("reset all cheats: dmg=1 speed=1 lifesteal=0 crit=0 autorevive=off");
    }
    else if (strcmp(buf, "scandraw") == 0)
    {
        if (!g_dev) { ConPrint("no device"); }
        else
        {
            void** vt = vtable(g_dev);
            ConPrint("scanning device vtable slots 60..100 (looking for ret imm16)");
            for (int slot = 60; slot <= 100; ++slot)
            {
                DWORD fn = (DWORD)vt[slot];
                if (!fn || !ReadablePtr((void*)fn)) continue;
                int found = 0;
                int imm = -1;
                for (int i = 0; i < 0x800 - 3; ++i)
                {
                    BYTE* q = (BYTE*)fn + i;
                    if (q[0] == 0xC2)
                    {
                        int v = q[1] | (q[2] << 8);
                        if (v == 0x10 || v == 0x14 || v == 0x20 || v == 0x0C)
                        {
                            imm = v; ++found;
                            if (found >= 2) break;
                        }
                    }
                }
                if (found)
                    ConPrint("  slot %d  fn=%08X  ret %02X (%d args)", slot, fn, imm, imm / 4);
            }
            ConPrint("scandraw done");
        }
    }
    else if (strcmp(buf, "drawstats") == 0)
    {
        ConPrint("draw slots 81..84: %u %u %u %u",
                 g_drawCnt[0], g_drawCnt[1], g_drawCnt[2], g_drawCnt[3]);
    }
    else if (strcmp(buf, "blobcount") == 0)
    {
        ConPrint("blob particles: %u", g_blobCount);
    }
    else if (strcmp(buf, "specialhits") == 0)
    {
        ConPrint("special ranged branch hits: %u", g_specialHits);
    }
    else if (strncmp(buf, "autogen", 7) == 0)
    {
        if (buf[7] != 0) SetAutogen(atoi(buf + 8) != 0);
        ConPrint("autogen: %s  (1=on 0=off)", g_autogen ? "ON" : "OFF");
    }
    else if (strcmp(buf, "levelinfo") == 0)
    {
        ConPrint("level obj=%08X active=%d id=%s file=%s autogen=%d",
                 g_levelObj, (int)g_lvActive, g_lvId, g_lvFile, (int)g_autogen);
        char list[256] = { 0 };
        for (int i = 0; i < g_seenBugCount; ++i)
        {
            if (i) strcat_s(list, ",");
            strcat_s(list, g_seenBugs[i]);
        }
        ConPrint("bugs seen (%d): %s", g_seenBugCount, list);
    }
    else if (strcmp(buf, "levelend") == 0)
    {
        WriteMarker("manual");
        ConPrint("marker written (manual)");
    }
    else if (strcmp(buf, "flows") == 0)
    {
        DWORD lv = g_levelObj;
        ConPrint("level=%08X  scanning +-0x6000 ...", lv);
        if (!lv)
        {
            ConPrint("no level object");
        }
        else
        {
            int hits = 0;
            for (int base = -0x6000; base < 0x6000; base += 4)
            {
                BYTE* q = (BYTE*)lv + base;
                if (!ReadablePtr(q) || !ReadablePtr(q + 64)) continue;
                int v[16];
                memcpy(v, q, sizeof(v));
                bool ok = true;
                for (int g = 0; g < 4 && ok; ++g)
                {
                    if (v[g * 4] < 0 || v[g * 4] > 3) ok = false;
                    for (int k = 1; k < 4; ++k)
                        if (v[g * 4 + k] < 0 || v[g * 4 + k] > 600) ok = false;
                }
                if (!ok) continue;
                int nz = 0;
                for (int i = 0; i < 16; ++i) if (v[i]) ++nz;
                if (nz < 3) continue;
                ConPrint("cand %08X:", (DWORD)q);
                for (int g = 0; g < 4; ++g)
                    ConPrint("   flow%d: %d %d %d %d", v[g * 4], v[g * 4 + 1],
                             v[g * 4 + 2], v[g * 4 + 3]);
                if (++hits >= 4) break;
            }
            ConPrint("flows candidates: %d", hits);
        }
    }
    else if (strncmp(buf, "findrgb ", 8) == 0)
    {
        int r = 0, g = 0, b = 0;
        if (sscanf_s(buf + 8, "%d %d %d", &r, &g, &b) < 3)
        {
            ConPrint("usage: findrgb <r 0-255> <g> <b>");
        }
        else
        {
            float fr = r / 255.0f, fg = g / 255.0f, fb = b / 255.0f;
            DWORD argb = 0xFF000000u | ((DWORD)r << 16) | ((DWORD)g << 8) | (DWORD)b;
            ConPrint("findrgb %d,%d,%d  float=(%.3f,%.3f,%.3f) argb=%08X",
                     r, g, b, fr, fg, fb, argb);

            int hitFloat = 0, hitArgb = 0;
            SYSTEM_INFO si; GetSystemInfo(&si);
            BYTE* p = (BYTE*)si.lpMinimumApplicationAddress;
            BYTE* maxp = (BYTE*)si.lpMaximumApplicationAddress;
            MEMORY_BASIC_INFORMATION mbi;

            while (p < maxp && VirtualQuery(p, &mbi, sizeof(mbi)) == sizeof(mbi))
            {
                BYTE* base = (BYTE*)mbi.BaseAddress;
                SIZE_T size = mbi.RegionSize;
                bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                          !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                          (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY));
                if (ok && size <= 32u * 1024 * 1024)
                {
                    for (BYTE* q = base; q + 16 < base + size; q += 4)
                    {
                        // 浮点三元组
                        float v0, v1, v2;
                        memcpy(&v0, q, 4); memcpy(&v1, q + 4, 4); memcpy(&v2, q + 8, 4);
                        if (fabsf(v0 - fr) < 0.02f && fabsf(v1 - fg) < 0.02f && fabsf(v2 - fb) < 0.02f)
                        {
                            if (hitFloat < 8)
                                ConPrint("  float3 @%08X  %.3f %.3f %.3f", (DWORD)q, v0, v1, v2);
                            ++hitFloat;
                        }
                        // ARGB
                        DWORD dv;
                        memcpy(&dv, q, 4);
                        if (dv == argb)
                        {
                            if (hitArgb < 8) ConPrint("  argb @%08X", (DWORD)q);
                            ++hitArgb;
                        }
                    }
                }
                p = base + size;
            }
            ConPrint("findrgb done: float3 hits=%d argb hits=%d", hitFloat, hitArgb);
        }
    }
    else if (strncmp(buf, "findflow ", 9) == 0)
    {
        int a = 0, b = 0, c = 0;
        if (sscanf_s(buf + 9, "%d %d %d", &a, &b, &c) < 2)
        {
            ConPrint("usage: findflow <v2> <v3> [v4]");
        }
        else
        {
            int found = 0;
            SYSTEM_INFO si; GetSystemInfo(&si);
            BYTE* p = (BYTE*)si.lpMinimumApplicationAddress;
            BYTE* maxp = (BYTE*)si.lpMaximumApplicationAddress;
            MEMORY_BASIC_INFORMATION mbi;
            while (p < maxp && VirtualQuery(p, &mbi, sizeof(mbi)) == sizeof(mbi))
            {
                BYTE* base = (BYTE*)mbi.BaseAddress;
                SIZE_T size = mbi.RegionSize;
                bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                          !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                          (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY));
                if (ok && size <= 32u * 1024 * 1024)
                {
                    for (BYTE* q = base; q + 16 < base + size; q += 4)
                    {
                        int v2, v3, v4;
                        memcpy(&v2, q, 4);
                        if (v2 != a) continue;
                        memcpy(&v3, q + 4, 4);
                        if (v3 != b) continue;
                        if (c)
                        {
                            memcpy(&v4, q + 8, 4);
                            if (v4 != c) continue;
                        }
                        ConPrint("hit %08X: %d %d %d | prev: %d %d %d %d | next: %d %d %d",
                                 (DWORD)q, v2, v3, *(int*)(q + 8),
                                 *(int*)(q - 16), *(int*)(q - 12),
                                 *(int*)(q - 8), *(int*)(q - 4),
                                 *(int*)(q + 12), *(int*)(q + 16), *(int*)(q + 20));
                        if (++found >= 6) break;
                    }
                }
                if (found >= 6) break;
                p = base + size;
            }
            ConPrint("findflow %d %d %d -> %d hits", a, b, c, found);
        }
    }
    else if (strncmp(buf, "flowdump ", 9) == 0)
    {
        DWORD addr = (DWORD)strtoul(buf + 9, nullptr, 16);
        for (int i = -4; i < 20; i += 4)
            ConPrint("  %08X: %d %d %d %d", addr + i * 4,
                     *(int*)(addr + i * 4), *(int*)(addr + i * 4 + 4),
                     *(int*)(addr + i * 4 + 8), *(int*)(addr + i * 4 + 12));
    }
    else if (strcmp(buf, "sreload") == 0)
    {
        LoadSpawnRules();
        ConPrint("spawn rules reloaded: %d", g_spawnRuleCount);
    }
    else if (strncmp(buf, "findstr ", 8) == 0)
    {
        const char* nm = buf + 8;
        DWORD p = FindGameCString(nm);
        ConPrint("findstr '%s' -> %08X (cache=%d)", nm, p, g_nameCacheCount);
        for (int i = 0; i < g_nameCacheCount; ++i)
            ConPrint("  cache[%d] %s -> %08X", i, g_nameCache[i].name, g_nameCache[i].ptr);
    }
    else if (strcmp(buf, "spawnrules") == 0)
    {
        ConPrint("spawn rules: %d  applied=%u  log=%d",
                 g_spawnRuleCount, g_spawnApplied, (int)g_spawnLogOn);
        for (int i = 0; i < g_spawnRuleCount && i < 16; ++i)
        {
            SpawnRule* r = &g_spawnRules[i];
            if (r->kind == 0)
                ConPrint("  map %s -> %s", r->from, r->to);
            else if (r->kind == 1)
                ConPrint("  lane %d for %s", r->arg, r->from);
            else
                ConPrint("  side %d for %s", r->arg, r->from);
        }
    }
    else if (strncmp(buf, "spawnlog", 8) == 0)
    {
        g_spawnLogOn = (buf[8] != 0) ? (atoi(buf + 9) != 0) : !g_spawnLogOn;
        ConPrint("spawn log: %s", g_spawnLogOn ? "ON" : "OFF");
    }
    else if (strcmp(buf, "ver") == 0)
    {
        ConPrint("BugBits Hook v5.5  dmgHook=%d atkHook=%d spawnHook=%d extras=%d",
                 (int)g_dmgHooked, (int)g_atkHooked, (int)g_spawnHooked, g_extraCount);
        ConPrint("lifesteal=%.0f%% (global)   healTotal=%.0f", g_lifesteal * 100.0f, g_healTotal);
    }
    else if (strcmp(buf, "healstat") == 0)
    {
        ConPrint("heal: hits=%u total=%.1f (我方 %.1f / 敌方 %.1f)  lifesteal=%.0f%%",
                 g_healHits, g_healTotal, g_healAlly, g_healEnemy,
                 g_lifesteal * 100.0f);
    }
    else if (strcmp(buf, "combat") == 0)
    {
        ConPrint("crit %.0f%% x%.1f (hits %u)  lifesteal %.0f%%  accum %.1f",
                 g_critChance * 100, g_critMult, g_critCount, g_lifesteal * 100, g_dmgAccum);
        ConPrint("lifesteal: %u 次，累计治疗 %.0f HP", g_healHits, g_healTotal);
    }
    else if (strcmp(buf, "perf") == 0)
    {
        ConPrint("fps=%.0f frames=%llu speed=%.2fx dmg=%u proj=%u", g_fps, g_frames, g_speed, g_dmgCalls, g_projCalls);
    }
    else if (strcmp(buf, "sides") == 0)
    {
        if (g_foundCount == 0) { ConPrint("(empty, rescanning...)"); ScanUnits(); }
        CmdSides();
    }
    else if (strncmp(buf, "setmax ", 7) == 0)
    {
        // setmax <hp> [side]
        float v = (float)atof(buf + 7);
        const char* sp = strchr(buf + 7, ' ');
        int side = sp ? atoi(sp + 1) : -1;
        CmdSetMax(v, side);
    }
    else if (strncmp(buf, "killside ", 9) == 0)
    {
        CmdKillSide(atoi(buf + 9));
    }
    else if (strcmp(buf, "interp") == 0)
    {
        CmdInterp();
    }
    else if (strncmp(buf, "snap ", 5) == 0)
    {
        DWORD a = (DWORD)strtoul(buf + 5, nullptr, 16);
        CmdSnap(a);
    }
    else if (strncmp(buf, "dump ", 5) == 0)
    {
        DWORD a = (DWORD)strtoul(buf + 5, nullptr, 16);
        int n = 8;
        const char* sp = strchr(buf + 5, ' ');
        if (sp) n = atoi(sp + 1);
        CmdDump(a, n);
    }
    else if (strncmp(buf, "vec ", 4) == 0)
    {
        DWORD a = (DWORD)strtoul(buf + 4, nullptr, 16);
        CmdVec(a);
    }
    else if (strcmp(buf, "list") == 0)
    {
        if (g_foundCount == 0)
        {
            ConPrint("(empty, rescanning...)");
            ScanUnits();
        }
        ListUnits();
    }
    else if (strncmp(buf, "sethp ", 6) == 0)
    {
        float v = (float)atof(buf + 6);
        int n = 0;
        for (int i = 0; i < g_foundCount; ++i)
        {
            *(float*)((BYTE*)g_found[i] + 0x440) = v;
            ++n;
        }
        ConPrint("set hp=%.0f on %d units", v, n);
    }
    else if (strcmp(buf, "clear") == 0)
    {
        g_logCount = 0;
    }
    else if (strcmp(buf, "help") == 0)
    {
        ConPrint("dmg <x> | god | normal | units");
        ConPrint("heal | kill | clear | help");
        ConPrint("scan | list | sethp <n>");
        ConPrint("refs | dump | vec | snap | interp");
        ConPrint("sides | setmax <hp> [side] | killside <side>");
        ConPrint("scanval <n> | refineval <n> | listval | writeval <n>");
        ConPrint("speed <x>   (1=normal, 3=3x faster, 0.5=slow)");
        ConPrint("revive [side] [hp] | autorevive <side> | autorevive");
        ConPrint("lastcmd (interpreter state at last spawn)");
        ConPrint("spawn <type>      (dry-run)");
        ConPrint("spawnforce <type>  (experimental)");
    }
    else
    {
        ConPrint("unknown: %s  (help)", buf);
    }
}

static int VkToChar(int vk, bool shift)
{
    if (vk >= VK_NUMPAD0 && vk <= VK_NUMPAD9) return '0' + (vk - VK_NUMPAD0);
    if (vk >= 'A' && vk <= 'Z') return shift ? vk : (vk - 'A' + 'a');
    if (vk >= '0' && vk <= '9') return vk;
    if (vk == VK_SPACE) return ' ';
    if (vk == VK_OEM_PERIOD) return '.';
    if (vk == VK_OEM_MINUS) return '-';
    if (vk == VK_OEM_PLUS) return '=';
    return 0;
}

static void ConsoleUpdate()
{
    // 游戏不在前台时，绝不读取全局键盘状态（否则会把别的窗口的输入吸进来）
    if (!GameFocused())
    {
        memset(g_keyDown, 0, sizeof(g_keyDown));
        return;
    }

    if (GetAsyncKeyState(VK_F4) & 1)
    {
        g_consoleOpen = !g_consoleOpen;
        ConPrint(g_consoleOpen ? "console opened" : "console closed");
    }
    if (!g_consoleOpen) return;

    bool shift = (GetAsyncKeyState(VK_SHIFT) & 0x8000) != 0;

    for (int vk = 8; vk < 256; ++vk)
    {
        bool down = (GetAsyncKeyState(vk) & 0x8000) != 0;
        bool was = g_keyDown[vk];
        g_keyDown[vk] = down;
        if (!down || was) continue;

        if (vk == VK_BACK)
        {
            if (g_inputLen > 0) g_input[--g_inputLen] = 0;
            continue;
        }
        if (vk == VK_RETURN)
        {
            ConExec(g_input);
            g_inputLen = 0;
            g_input[0] = 0;
            continue;
        }
        if (vk == VK_ESCAPE)
        {
            g_consoleOpen = false;
            continue;
        }

        int c = VkToChar(vk, shift);
        if (c && g_inputLen < (int)sizeof(g_input) - 2)
        {
            g_input[g_inputLen++] = (char)c;
            g_input[g_inputLen] = 0;
        }
    }
}

static void DrawConsoleUnused(IDirect3DDevice9* dev, int vpW, int vpH)
{
    if (!g_consoleOpen) return;

    const int h = 24;
    int top = vpH - h * 9 - 16;

    // 底板由调用方已设状态，这里直接画
    for (int i = 0; i < g_logCount; ++i)
        DrawStr(dev, 20, top + i * h, g_log[i], 0xFFCCEECC);

    // 输入行
    char line[128];
    sprintf_s(line, "> %s_", g_input);
    DrawStr(dev, 20, top + 8 * h, line, 0xFFFFFF66);
}

// ---------------------------------------------------------------- ceBug 创建钩子
// FUN_004b1ea0(type) -> ceBug*   入口 7 字节绝对立即数，可安全搬移
extern "C" __declspec(naked) void Hook_NewBug()
{
    __asm
    {
        mov  eax, dword ptr [esp + 4]
        mov  dword ptr [g_lastBugType], eax
        inc  dword ptr [g_newBugCalls]

        ; 抓解释器当前状态（不修改任何寄存器外的游戏状态）
        mov  eax, dword ptr [g_interpObj]
        test eax, eax
        je   skip_interp
        mov  ecx, dword ptr [eax + 0x18]
        mov  dword ptr [g_i18], ecx
        mov  ecx, dword ptr [eax + 0x20]
        mov  dword ptr [g_i20], ecx
        mov  ecx, dword ptr [eax + 0x24]
        mov  dword ptr [g_i24], ecx
        mov  ecx, dword ptr [eax + 0x28]
        mov  dword ptr [g_i28], ecx
        mov  ecx, dword ptr [eax + 0x2C]
        mov  dword ptr [g_i2C], ecx
        mov  ecx, dword ptr [eax + 0x44]
        mov  dword ptr [g_i44], ecx
        ; 恢复 eax 为类型名（原逻辑需要）
        mov  eax, dword ptr [g_lastBugType]
    skip_interp:
        jmp  dword ptr [g_newBugTramp]
    }
}



// ---------------------------------------------------------------- 鼠标独占（DirectInput）
struct DInputHook { DWORD vtbl; void* orig; };
static DInputHook g_diHooks[8];

static HRESULT C_GetDevState(void* self, DWORD cbData, void* data)
{
    void* orig = nullptr;
    DWORD vt = self ? *(DWORD*)self : 0;
    for (int i = 0; i < g_diHookCount; ++i)
        if (g_diHooks[i].vtbl == vt) { orig = g_diHooks[i].orig; break; }
    if (!orig && g_diHookCount > 0) orig = g_diHooks[0].orig;
    if (!orig) return -1;

    // 面板正在交互 + 这是鼠标（cbData 16/20）+ 用户要求独占 → 吞掉输入
    bool busy = g_panelOpen && (g_hoverBtn >= 0 || g_dragSlider >= 0);
    if (g_mouseBlock && busy && data && cbData <= 20)
    {
        memset(data, 0, cbData);
        return 0;
    }

    typedef HRESULT (__thiscall *PFN)(void*, DWORD, void*);
    return ((PFN)orig)(self, cbData, data);
}

extern "C" __declspec(naked) void Hook_GetDevState()
{
    __asm
    {
        push dword ptr [esp + 8]     // data
        push dword ptr [esp + 8]     // cbData（push 后偏移变了 → +8 还是 cbData）
        push ecx                     // this
        call C_GetDevState
        add  esp, 12
        ret  8
    }
}

static bool InRange(DWORD v, DWORD lo, DWORD hi) { return v >= lo && v < hi; }

static void InstallMouseHook()
{
    if (!g_mouseHookOn) return;
    if (g_diHookCount > 0) return;

    HMODULE di = GetModuleHandleA("dinput8.dll");
    if (!di) { Log("[mouse] dinput8 not loaded"); return; }

    BYTE* base = (BYTE*)di;
    IMAGE_DOS_HEADER* dos = (IMAGE_DOS_HEADER*)base;
    if (dos->e_magic != IMAGE_DOS_SIGNATURE) return;
    IMAGE_NT_HEADERS* nt = (IMAGE_NT_HEADERS*)(base + dos->e_lfanew);
    DWORD imgSize = nt->OptionalHeader.SizeOfImage;
    DWORD lo = (DWORD)base, hi = (DWORD)base + imgSize;

    SYSTEM_INFO si;
    GetSystemInfo(&si);
    BYTE* addr = (BYTE*)si.lpMinimumApplicationAddress;
    BYTE* maxAddr = (BYTE*)si.lpMaximumApplicationAddress;
    MEMORY_BASIC_INFORMATION mbi;
    int patched = 0;

    while (addr < maxAddr && VirtualQuery(addr, &mbi, sizeof(mbi)) == sizeof(mbi))
    {
        BYTE* rbase = (BYTE*)mbi.BaseAddress;
        SIZE_T rsize = mbi.RegionSize;
        bool ok = (mbi.State == MEM_COMMIT) && (mbi.Type == MEM_PRIVATE) &&
                  !(mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD)) &&
                  (mbi.Protect & (PAGE_READWRITE | PAGE_WRITECOPY)) &&
                  rsize <= 32u * 1024 * 1024;

        if (ok)
        {
            for (BYTE* q = rbase; q + 4 <= rbase + rsize; q += 4)
            {
                DWORD v = *(DWORD*)q;
                if (!InRange(v, lo, hi)) continue;          // 候选 vtable 地址在 dinput8 内
                if ((v & 3) != 0) continue;
                DWORD first = *(DWORD*)v;                    // vtable[0] 必须也指向 dinput8
                if (!InRange(first, lo, hi)) continue;

                DWORD slot9 = *(DWORD*)(v + 9 * 4);          // GetDeviceState
                if (!InRange(slot9, lo, hi)) continue;

                // 已钩过？
                bool dup = false;
                for (int i = 0; i < g_diHookCount; ++i)
                    if (g_diHooks[i].vtbl == v) { dup = true; break; }
                if (dup) continue;

                if (g_diHookCount >= 8) break;

                DWORD old = 0;
                if (!VirtualProtect((void*)(v + 9 * 4), 4, PAGE_READWRITE, &old)) continue;
                g_diHooks[g_diHookCount].vtbl = v;
                g_diHooks[g_diHookCount].orig = (void*)slot9;
                ++g_diHookCount;
                *(DWORD*)(v + 9 * 4) = (DWORD)Hook_GetDevState;
                VirtualProtect((void*)(v + 9 * 4), 4, old, &old);
                ++patched;
                if (patched >= 4) break;
            }
        }
        addr = rbase + rsize;
        if (patched >= 4) break;
    }
    Log("[mouse] dinput device vtables patched: %d", g_diHookCount);
}

// ---------------------------------------------------------------- 精灵（贴图图标）
static const char* PS_SPRITE_SRC =
    "sampler2D tex0 : register(s0);\n"
    "float4 main(float4 color : COLOR0, float2 uv : TEXCOORD0) : COLOR\n"
    "{\n"
    "    float4 t = tex2D(tex0, uv);\n"
    "    return float4(t.rgb * color.rgb, t.a * color.a);\n"
    "}\n";

static IDirect3DPixelShader9* g_psSprite = nullptr;
static int g_iconFlip = 2;      // 0=不翻 1=水平 2=垂直(正确) 3=都翻
static bool g_psSpriteTried = false;

static IDirect3DPixelShader9* GetSpriteShader(IDirect3DDevice9* dev)
{
    if (g_psSprite || g_psSpriteTried) return g_psSprite;
    g_psSpriteTried = true;

    HMODULE comp = LoadLibraryA("d3dcompiler_47.dll");
    if (!comp) comp = LoadLibraryA("d3dcompiler_43.dll");
    if (!comp) return nullptr;
    PFN_D3DCOMPILE compile = (PFN_D3DCOMPILE)GetProcAddress(comp, "D3DCompile");
    if (!compile) return nullptr;

    void* code = nullptr;
    void* err = nullptr;
    HRESULT hr = compile(PS_SPRITE_SRC, strlen(PS_SPRITE_SRC), "bb", nullptr, nullptr,
                         "main", "ps_2_0", 0, 0, &code, &err);
    if (FAILED(hr) || !code) { Log("[sprite] compile failed hr=0x%08X", (unsigned)hr); return nullptr; }

    void** vt = *(void***)code;
    typedef void* (__stdcall* PFN_GETPTR)(void*);
    PFN_GETPTR getPtr = (PFN_GETPTR)vt[3];
    void* buf = getPtr(code);
    if (SUCCEEDED(dev->CreatePixelShader((const DWORD*)buf, &g_psSprite)))
        Log("[sprite] shader=%p", g_psSprite);
    return g_psSprite;
}

// VTX: u32 w, u32 h, u32 f2, u32 f3, BGRA 像素（上下翻转）
static IDirect3DTexture9* LoadVtx(IDirect3DDevice9* dev, const char* path)
{
    FILE* f = nullptr;
    if (fopen_s(&f, path, "rb") != 0 || !f) return nullptr;

    unsigned int hdr[4] = { 0, 0, 0, 0 };
    if (fread(hdr, 4, 4, f) != 4) { fclose(f); return nullptr; }
    int w = (int)hdr[0], h = (int)hdr[1];
    if (w <= 0 || h <= 0 || w > 4096 || h > 4096) { fclose(f); return nullptr; }

    size_t bytes = (size_t)w * h * 4;
    BYTE* data = (BYTE*)malloc(bytes);
    if (!data) { fclose(f); return nullptr; }
    size_t got = fread(data, 1, bytes, f);
    fclose(f);
    if (got != bytes) { free(data); return nullptr; }

    IDirect3DTexture9* tex = nullptr;
    if (FAILED(dev->CreateTexture(w, h, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED, &tex, nullptr)))
    {
        free(data);
        return nullptr;
    }

    D3DLOCKED_RECT lr;
    if (SUCCEEDED(tex->LockRect(0, &lr, nullptr, 0)))
    {
        for (int y = 0; y < h; ++y)
        {
            const BYTE* srcRow = data + (size_t)(h - 1 - y) * w * 4;   // 翻转
            memcpy((BYTE*)lr.pBits + (size_t)y * lr.Pitch, srcRow, (size_t)w * 4);
        }
        tex->UnlockRect(0);
    }
    free(data);
    return tex;
}

static void DrawSprite(IDirect3DDevice9* dev, IDirect3DTexture9* tex, int x, int y,
                       int w, int h, DWORD color)
{
    IDirect3DPixelShader9* ps = GetSpriteShader(dev);
    if (!tex || !ps || !g_vs) return;

    dev->SetPixelShader(ps);
    dev->SetTexture(0, tex);
    dev->SetSamplerState(0, D3DSAMP_MINFILTER, D3DTEXF_LINEAR);
    dev->SetSamplerState(0, D3DSAMP_MAGFILTER, D3DTEXF_LINEAR);

    float uL = (g_iconFlip & 1) ? 1.0f : 0.0f;
    float uR = (g_iconFlip & 1) ? 0.0f : 1.0f;
    float vT = (g_iconFlip & 2) ? 1.0f : 0.0f;
    float vB = (g_iconFlip & 2) ? 0.0f : 1.0f;
    OV_VERT q[4] = {
        { (float)x,     (float)y,     0,1, color, uL, vT },
        { (float)(x+w), (float)y,     0,1, color, uR, vT },
        { (float)x,     (float)(y+h), 0,1, color, uL, vB },
        { (float)(x+w), (float)(y+h), 0,1, color, uR, vB },
    };
    dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
}

// ---------------------------------------------------------------- 中文图集（动态字库）
static IDirect3DTexture9* g_cjkTex = nullptr;
static const int CJK_CELL = 32;
static const int CJK_COLS = 16;
static const int CJK_MAX = 300;
static wchar_t g_cjkChars[CJK_MAX];
static int     g_cjkCount = 0;

static void CjkAddChar(wchar_t ch)
{
    if (ch <= 32) return;
    for (int i = 0; i < g_cjkCount; ++i)
        if (g_cjkChars[i] == ch) return;
    if (g_cjkCount >= CJK_MAX) return;
    g_cjkChars[g_cjkCount++] = ch;
}

static void CjkAddText(const wchar_t* s)
{
    if (!s) return;
    for (const wchar_t* p = s; *p; ++p) CjkAddChar(*p);
}

static int CjkIndex(wchar_t ch)
{
    for (int i = 0; i < g_cjkCount; ++i)
        if (g_cjkChars[i] == ch) return i;
    return -1;
}

static void BuildCjkAtlas(IDirect3DDevice9* dev)
{
    if (g_cjkTex) return;
    if (g_cjkCount <= 0) CjkAddText(L"单位列表车道页");

    int rows = (g_cjkCount + CJK_COLS - 1) / CJK_COLS;
    if (rows < 1) rows = 1;
    int W = CJK_COLS * CJK_CELL, H = rows * CJK_CELL;

    BITMAPINFO bi = {};
    bi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bi.bmiHeader.biWidth = W;
    bi.bmiHeader.biHeight = -H;
    bi.bmiHeader.biPlanes = 1;
    bi.bmiHeader.biBitCount = 32;
    bi.bmiHeader.biCompression = BI_RGB;

    void* bits = nullptr;
    HDC dc = CreateCompatibleDC(nullptr);
    HBITMAP dib = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, &bits, nullptr, 0);
    if (!dib || !bits) { if (dc) DeleteDC(dc); return; }

    HGDIOBJ oldBmp = SelectObject(dc, dib);
    memset(bits, 0, (size_t)W * H * 4);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(255, 255, 255));
    HFONT font = CreateFontW(24, 0, 0, 0, FW_BOLD, 0, 0, 0, DEFAULT_CHARSET,
                             OUT_TT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
                             FF_DONTCARE, L"Microsoft YaHei");
    HGDIOBJ oldFont = SelectObject(dc, font);

    for (int i = 0; i < g_cjkCount; ++i)
    {
        wchar_t ch[2] = { g_cjkChars[i], 0 };
        TextOutW(dc, (i % CJK_COLS) * CJK_CELL + 2, (i / CJK_COLS) * CJK_CELL + 2, ch, 1);
    }
    GdiFlush();

    if (SUCCEEDED(dev->CreateTexture(W, H, 1, 0, D3DFMT_A8R8G8B8, D3DPOOL_MANAGED, &g_cjkTex, nullptr)))
    {
        D3DLOCKED_RECT lr;
        if (SUCCEEDED(g_cjkTex->LockRect(0, &lr, nullptr, 0)))
        {
            int copyW = W * 4;
            if (copyW > lr.Pitch) copyW = lr.Pitch;
            for (int yy = 0; yy < H; ++yy)
                memcpy((BYTE*)lr.pBits + (size_t)yy * lr.Pitch,
                       (BYTE*)bits + (size_t)yy * W * 4, (size_t)copyW);
            g_cjkTex->UnlockRect(0);
        }
    }

    SelectObject(dc, oldFont);
    DeleteObject(font);
    SelectObject(dc, oldBmp);
    DeleteObject(dib);
    DeleteDC(dc);
    Log("[cjk] chars=%d tex=%p", g_cjkCount, g_cjkTex);
}

static void DrawAsciiChar(IDirect3DDevice9* dev, int x, int y, char ch, DWORD color)
{
    if (!g_fontTex) return;
    int c = (unsigned char)ch;
    if (c < 32 || c > 126) c = '?';
    int idx = c - 32;
    float u0 = (float)((idx % COLS) * CELL_W) / (float)(COLS * CELL_W);
    float v0 = (float)((idx / COLS) * CELL_H) / (float)(ROWS * CELL_H);
    float u1 = u0 + (float)CELL_W / (float)(COLS * CELL_W);
    float v1 = v0 + (float)CELL_H / (float)(ROWS * CELL_H);
    OV_VERT q[4] = {
        { (float)x,           (float)y,           0,1, color, u0, v0 },
        { (float)x + CELL_W,  (float)y,           0,1, color, u1, v0 },
        { (float)x,           (float)y + CELL_H,  0,1, color, u0, v1 },
        { (float)x + CELL_W,  (float)y + CELL_H,  0,1, color, u1, v1 },
    };
    dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
}

static void DrawTextW(IDirect3DDevice9* dev, int x, int y, const wchar_t* text, DWORD color)
{
    if (!text) return;
    int rows = (g_cjkCount + CJK_COLS - 1) / CJK_COLS;
    if (rows < 1) rows = 1;

    for (const wchar_t* p = text; *p; ++p)
    {
        wchar_t ch = *p;
        if (ch < 128)
        {
            dev->SetTexture(0, g_fontTex);
            DrawAsciiChar(dev, x, y, (char)ch, color);
            x += CELL_W;
        }
        else
        {
            int idx = CjkIndex(ch);
            if (idx < 0) { x += CJK_CELL; continue; }
            dev->SetTexture(0, g_cjkTex);
            float u0 = (float)((idx % CJK_COLS) * CJK_CELL) / (float)(CJK_COLS * CJK_CELL);
            float v0 = (float)((idx / CJK_COLS) * CJK_CELL) / (float)(rows * CJK_CELL);
            float u1 = u0 + (float)CJK_CELL / (float)(CJK_COLS * CJK_CELL);
            float v1 = v0 + (float)CJK_CELL / (float)(rows * CJK_CELL);
            OV_VERT q[4] = {
                { (float)x,             (float)y,             0,1, color, u0, v0 },
                { (float)x + CJK_CELL,  (float)y,             0,1, color, u1, v0 },
                { (float)x,             (float)y + CJK_CELL,  0,1, color, u0, v1 },
                { (float)x + CJK_CELL,  (float)y + CJK_CELL,  0,1, color, u1, v1 },
            };
            dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
            x += CJK_CELL;
        }
    }
    dev->SetTexture(0, g_fontTex);
}


static void DrawStrCN(IDirect3DDevice9* dev, int x, int y, const wchar_t* text, DWORD color)
{
    if (!text || !g_cjkTex || !g_vs || !g_ps) return;
    dev->SetTexture(0, g_cjkTex);
    int rows = (g_cjkCount + CJK_COLS - 1) / CJK_COLS;
    if (rows < 1) rows = 1;

    for (const wchar_t* p = text; *p; ++p)
    {
        int idx = CjkIndex(*p);
        if (idx < 0) { x += CJK_CELL; continue; }
        float u0 = (float)((idx % CJK_COLS) * CJK_CELL) / (float)(CJK_COLS * CJK_CELL);
        float v0 = (float)((idx / CJK_COLS) * CJK_CELL) / (float)(rows * CJK_CELL);
        float u1 = u0 + (float)CJK_CELL / (float)(CJK_COLS * CJK_CELL);
        float v1 = v0 + (float)CJK_CELL / (float)(rows * CJK_CELL);
        OV_VERT q[4] = {
            { (float)x,             (float)y,             0,1, color, u0, v0 },
            { (float)x + CJK_CELL,  (float)y,             0,1, color, u1, v0 },
            { (float)x,             (float)y + CJK_CELL,  0,1, color, u0, v1 },
            { (float)x + CJK_CELL,  (float)y + CJK_CELL,  0,1, color, u1, v1 },
        };
        dev->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP, 2, q, sizeof(OV_VERT));
        x += CJK_CELL;
    }
    dev->SetTexture(0, g_fontTex);
}

// ---------------------------------------------------------------- 单位部署面板
#define MAX_UNITDEF 64
#define UNIT_PAGE_SIZE 5
#define UNIT_LANES 4
struct UnitDef
{
    char  name[32];
    wchar_t cn[24];
    float price;
    float reload;
    float hp, speed, melee, ranged, special;
    int   canFly;
    float cd;
    char  iconPath[96];
    IDirect3DTexture9* icon;
    int   order;
    int   locked;              // 排序号（来自 unit_names.vsc 的行号）
};
static UnitDef g_unitDefs[MAX_UNITDEF];
static int     g_unitDefCount = 0;
static bool    g_unitPanel = false;
static float   g_unitPanelCost = 0.0f;
static int     g_unitHover = -1;
static int     g_unitPage = 0;
static int     g_unitLane = 0;
static int     g_unitHoverBtn = -1;    // 0=上页 1=下页 2..5=车道
static DWORD   g_unitLastTickMs = 0;

static void ParseSpFile(const char* path, UnitDef* u, int stage)
{
    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") != 0 || !f) return;
    char line[256];
    while (fgets(line, sizeof(line), f))
    {
        char* p = line;
        if ((unsigned char)p[0] == 0xEF) p += 3;
        while (*p == ' ' || *p == '\t') ++p;
        if (strncmp(p, "sp ", 3) != 0) continue;
        p += 3;
        char key[40] = { 0 };
        int k = 0;
        while (*p && *p != ' ' && *p != '\t' && k < 39) key[k++] = *p++;
        while (*p == ' ' || *p == '\t') ++p;
        if (stage == 0 && _stricmp(key, "ButtonImage") == 0)
        {
            char* e = p;
            while (*e && *e != '\r' && *e != '\n') ++e;
            *e = 0;
            strcpy_s(u->iconPath, p);
            continue;
        }
        float v = (float)atof(p);
        if (stage == 0)
        {
            if (_stricmp(key, "Price") == 0)           u->price = v;
            else if (_stricmp(key, "ReloadTime") == 0) u->reload = v;
            else if (_stricmp(key, "ButtonImage") == 0)
            {
                // 值不是数字，直接取原始字符串
            }
        }
        else
        {
            if (_stricmp(key, "InitialHealth") == 0)    u->hp = v;
            else if (_stricmp(key, "Speed") == 0)       u->speed = v;
            else if (_stricmp(key, "MeleeDamage") == 0) u->melee = v;
            else if (_stricmp(key, "RangedDamage") == 0) u->ranged = v;
            else if (_stricmp(key, "SpecialDamage") == 0) u->special = v;
            else if (_stricmp(key, "CanFly") == 0)      u->canFly = (int)v;
        }
    }
    fclose(f);
}

// 读取 data\scripts\unit_names.vsc（UTF-8）：英文名 中文名
static void LoadUnitNames(const char* base)
{
    char path[MAX_PATH];
    sprintf_s(path, "%sdata\\scripts\\unit_names.vsc", base);
    FILE* f = nullptr;
    if (fopen_s(&f, path, "rb") != 0 || !f) { Log("[unit] no unit_names.vsc"); return; }

    char line[256];
    int order = 0;
    while (fgets(line, sizeof(line), f))
    {
        char* p = line;
        if ((unsigned char)p[0] == 0xEF) p += 3;
        while (*p == ' ' || *p == '\t') ++p;
        if (*p == '#' || *p == ';' || *p == '\r' || *p == '\n' || !*p) continue;
        ++order;

        char en[40] = { 0 };
        int k = 0;
        while (*p && *p != ' ' && *p != '\t' && k < 39) en[k++] = *p++;
        while (*p == ' ' || *p == '\t') ++p;
        char* cnStart = p;
        char* e = cnStart;
        while (*e && *e != '\r' && *e != '\n') ++e;
        *e = 0;

        for (int i = 0; i < g_unitDefCount; ++i)
        {
            if (_stricmp(g_unitDefs[i].name, en) != 0) continue;
            wchar_t wbuf[24] = { 0 };
            MultiByteToWideChar(CP_UTF8, 0, cnStart, -1, wbuf, 23);
            wcscpy_s(g_unitDefs[i].cn, wbuf);
            g_unitDefs[i].order = order;
            CjkAddText(wbuf);
            break;
        }
    }
    fclose(f);
}

// ---------------------------------------------------------------- 解锁判定
static bool g_kingUnlocked = false;

struct NameSet
{
    char items[64][40];
    int  count;
};

static bool NameSetHas(NameSet* s, const char* name)
{
    for (int i = 0; i < s->count; ++i)
        if (_stricmp(s->items[i], name) == 0) return true;
    return false;
}

static void NameSetAdd(NameSet* s, const char* name)
{
    if (s->count >= 64) return;
    strcpy_s(s->items[s->count++], name);
}

static char g_activeProfile[64] = "";
static DWORD g_profStamp = 0;
static DWORD g_cfgStamp = 0;

static DWORD FileStamp(const char* path)
{
    WIN32_FILE_ATTRIBUTE_DATA d;
    if (!GetFileAttributesExA(path, GetFileExInfoStandard, &d)) return 0;
    return d.ftLastWriteTime.dwLowDateTime ^ d.ftLastWriteTime.dwHighDateTime;
}

static void SaveDir(char* out, int cap)
{
    const char* pd = getenv("ProgramData");
    if (!pd) pd = "C:\\ProgramData";
    sprintf_s(out, cap, "%s\\AlderGames\\BugBits", pd);
}

static void ReadActiveProfileName(char* out, int cap)
{
    strcpy_s(out, cap, "profile0");
    char dir[MAX_PATH], path[MAX_PATH];
    SaveDir(dir, MAX_PATH);
    sprintf_s(path, "%s\\config.vsc", dir);
    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") != 0 || !f) return;
    char line[256];
    while (fgets(line, sizeof(line), f))
    {
        char* q = strstr(line, "LastProfile");
        if (!q) continue;
        char* p = q + 11;
        while (*p == ' ' || *p == '\t') ++p;
        int k = 0;
        while (*p && *p != ' ' && *p != '\t' && *p != '\r' && *p != '\n' && k < cap - 1)
            out[k++] = *p++;
        out[k] = 0;
        break;
    }
    fclose(f);
}

static void LoadProfileLocks()
{
    NameSet unlocked = {};
    NameSet alwaysLock = {};
    NameSet kings = {};
    bool level25done = false;

    char dir[MAX_PATH], path[MAX_PATH];
    SaveDir(dir, MAX_PATH);
    ReadActiveProfileName(g_activeProfile, 64);
    sprintf_s(path, "%s\\%s.vsc", dir, g_activeProfile);

    FILE* f = nullptr;
    if (fopen_s(&f, path, "r") == 0 && f)
    {
        char line[512];
        while (fgets(line, sizeof(line), f))
        {
            char* q = strstr(line, "UnlockBug \"");
            if (q)
            {
                char nm[40] = { 0 };
                int k = 0;
                for (char* c = q + 11; *c && *c != '"' && k < 39; ++c) nm[k++] = *c;
                if (k) NameSetAdd(&unlocked, nm);
                continue;
            }
            if (strstr(line, "CompleteLevel \"level_25\"")) level25done = true;
        }
        fclose(f);
    }

    g_profStamp = FileStamp(path);
    sprintf_s(path, "%s\\config.vsc", dir);
    g_cfgStamp = FileStamp(path);

    char base[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;
    sprintf_s(path, "%sdata\\scripts\\unit_unlock.vsc", base);

    if (fopen_s(&f, path, "r") == 0 && f)
    {
        char line[256];
        while (fgets(line, sizeof(line), f))
        {
            char* q = line;
            if ((unsigned char)q[0] == 0xEF) q += 3;
            while (*q == ' ' || *q == '\t') ++q;
            if (*q == '#' || *q == ';' || *q == '\r' || *q == '\n' || !*q) continue;

            char key[32] = { 0 };
            int k = 0;
            while (*q && *q != ' ' && *q != '\t' && k < 31) key[k++] = *q++;
            while (*q == ' ' || *q == '\t') ++q;
            char val[40] = { 0 };
            k = 0;
            while (*q && *q != ' ' && *q != '\t' && *q != '\r' && *q != '\n' && k < 39) val[k++] = *q++;

            if (_stricmp(key, "always_locked") == 0)      NameSetAdd(&alwaysLock, val);
            else if (_stricmp(key, "king") == 0)          NameSetAdd(&kings, val);
            else if (_stricmp(key, "king_unlocked") == 0) level25done = (atoi(val) != 0);
        }
        fclose(f);
    }

    g_kingUnlocked = level25done;

    for (int i = 0; i < g_unitDefCount; ++i)
    {
        UnitDef* u = &g_unitDefs[i];
        int locked;
        if (NameSetHas(&alwaysLock, u->name)) locked = 1;
        else if (NameSetHas(&kings, u->name)) locked = level25done ? 0 : 1;
        else if (!NameSetHas(&unlocked, u->name)) locked = 1;
        else locked = 0;
        u->locked = locked;
    }

    int nUnlocked = 0;
    for (int i = 0; i < g_unitDefCount; ++i) if (!g_unitDefs[i].locked) ++nUnlocked;
    Log("[unit] profile=%s unlocks %d/%d kings %s", g_activeProfile, nUnlocked,
        g_unitDefCount, level25done ? "ON" : "off");
}

static void SortUnitsByLock()
{
    for (int i = 0; i < g_unitDefCount; ++i)
        for (int j = i + 1; j < g_unitDefCount; ++j)
        {
            int si = g_unitDefs[i].locked, sj = g_unitDefs[j].locked;
            bool swap = false;
            if (sj < si) swap = true;
            else if (sj == si && g_unitDefs[j].order < g_unitDefs[i].order) swap = true;
            if (swap)
            {
                UnitDef t = g_unitDefs[i];
                g_unitDefs[i] = g_unitDefs[j];
                g_unitDefs[j] = t;
            }
        }
}

static void CheckProfileReload()
{
    static DWORD lastCheck = 0;
    DWORD now = GetTickCount();
    if (now - lastCheck < 1500) return;
    lastCheck = now;

    char dir[MAX_PATH], path[MAX_PATH];
    SaveDir(dir, MAX_PATH);

    char name[64] = "";
    ReadActiveProfileName(name, 64);
    sprintf_s(path, "%s\\%s.vsc", dir, name);
    DWORD ps = FileStamp(path);
    sprintf_s(path, "%s\\config.vsc", dir);
    DWORD cs = FileStamp(path);

    if (_stricmp(name, g_activeProfile) != 0 || ps != g_profStamp || cs != g_cfgStamp)
    {
        Log("[unit] profile changed -> reload");
        if (g_lvActive) g_endByProfile = 1;
        LoadProfileLocks();
        SortUnitsByLock();
    }
}


static void LoadUnitDefs()
{
    g_unitDefCount = 0;
    char base[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;

    char pattern[MAX_PATH];
    sprintf_s(pattern, "%sdata\\scripts\\buginfos\\*.vsc", base);

    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA(pattern, &fd);
    if (h == INVALID_HANDLE_VALUE) { Log("[unit] no buginfos"); return; }

    do
    {
        if (g_unitDefCount >= MAX_UNITDEF) break;
        char fname[64];
        strcpy_s(fname, fd.cFileName);
        char* dot = strrchr(fname, '.');
        if (!dot) continue;
        *dot = 0;

        UnitDef* u = &g_unitDefs[g_unitDefCount];
        ZeroMemory(u, sizeof(*u));
        strcpy_s(u->name, fname);
        u->reload = 10.0f;
        u->order = 1000;

        char path[MAX_PATH];
        sprintf_s(path, "%sdata\\scripts\\buginfos\\%s.vsc", base, fname);
        ParseSpFile(path, u, 0);
        sprintf_s(path, "%sdata\\scripts\\bugs\\%s.vsc", base, fname);
        ParseSpFile(path, u, 1);
        wcscpy_s(u->cn, L"");

        ++g_unitDefCount;
    } while (FindNextFileA(h, &fd));
    FindClose(h);


    // UI 固定文案的字符也加进字库
    CjkAddText(L"单位列表价格冷却车道翻页上一页下一页总消耗我方敌方总价生命速度攻击飞行秒");
    LoadUnitNames(base);

    // 先按 unit_names.vsc 的行号排，未列出的排最后（同 order 时按价格）
    for (int i = 0; i < g_unitDefCount; ++i)
        for (int j = i + 1; j < g_unitDefCount; ++j)
            if (g_unitDefs[j].order < g_unitDefs[i].order ||
                (g_unitDefs[j].order == g_unitDefs[i].order &&
                 g_unitDefs[j].price < g_unitDefs[i].price))
            {
                UnitDef t = g_unitDefs[i];
                g_unitDefs[i] = g_unitDefs[j];
                g_unitDefs[j] = t;
            }

    LoadProfileLocks();
    SortUnitsByLock();
    CjkAddText(L"未解锁");
    Log("[unit] loaded %d defs, %d cjk chars", g_unitDefCount, g_cjkCount);
    for (int i = 0; i < g_unitDefCount && i < 8; ++i)
        Log("[unit]  #%d %s order=%d", i, g_unitDefs[i].name, g_unitDefs[i].order);
}

static const int UP_W = 540;
static const int UP_CELL_H = 116;
static const int UP_ROWS = UNIT_PAGE_SIZE;
static const int UP_HEAD = 36;
static const int UP_FOOT = 46;
static int UnitPageCount()
{
    int pc = (g_unitDefCount + UNIT_PAGE_SIZE - 1) / UNIT_PAGE_SIZE;
    return pc < 1 ? 1 : pc;
}
static int UnitPanelH() { return UP_HEAD + UP_ROWS * UP_CELL_H + UP_FOOT; }

static void UnitPanelSet(bool on)
{
    g_unitPanel = on;
    Log("[unit] panel set %d", (int)on);
}

static void UnitPanelUpdate(int vpW)
{
    CheckProfileReload();
    if (!GameFocused()) return;
    if (GetAsyncKeyState(VK_F10) & 1)
    {
        BorderlessSet(!g_borderless);
    }
    if (GetAsyncKeyState(VK_F9) & 1)
    {
        KeepRunSet(!g_keepRunning);
    }
    if (GetAsyncKeyState(VK_F8) & 1)
    {
        g_iconFlip = (g_iconFlip + 1) & 3;
        Log("[icon] flip=%d", g_iconFlip);
    }
    if (GetAsyncKeyState(VK_F7) & 1)
    {
        g_unitPanel = !g_unitPanel;
        Log("[unit] panel %s", g_unitPanel ? "on" : "off");
    }

    DWORD now = GetTickCount();
    float dt = (g_unitLastTickMs && now > g_unitLastTickMs)
             ? (float)(now - g_unitLastTickMs) / 1000.0f : 0.0f;
    if (dt > 0.5f) dt = 0.5f;
    g_unitLastTickMs = now;
    for (int i = 0; i < g_unitDefCount; ++i)
        if (g_unitDefs[i].cd > 0.0f)
        {
            g_unitDefs[i].cd -= dt;
            if (g_unitDefs[i].cd < 0.0f) g_unitDefs[i].cd = 0.0f;
        }

    g_unitHover = -1;
    g_unitHoverBtn = -1;
    if (!g_unitPanel) return;

    int cx = 0, cy = 0;
    if (!GetClientCursor(&cx, &cy)) return;

    int px = (vpW - UP_W) / 2 + g_unitOffX;
    int py = 16 + g_unitOffY;
    if (px < 8) px = 8;
    if (px > vpW - UP_W - 8) px = vpW - UP_W - 8;
    if (px < 8) px = 8;
    g_unitX = px; g_unitY = py; g_unitW = UP_W; g_unitH = UnitPanelH();
    int lx = cx - px, ly = cy - py;
    int fy = UP_HEAD + UP_ROWS * UP_CELL_H;
    if (ly >= fy && ly < fy + 32)
    {
        if (lx >= 10 && lx < 86)        g_unitHoverBtn = 0;
        else if (lx >= 94 && lx < 170)  g_unitHoverBtn = 1;
        else if (lx >= 196 && lx < 236) g_unitHoverBtn = 2;
        else if (lx >= 240 && lx < 280) g_unitHoverBtn = 3;
        else if (lx >= 284 && lx < 324) g_unitHoverBtn = 4;
        else if (lx >= 328 && lx < 368) g_unitHoverBtn = 5;
    }
    else if (ly >= UP_HEAD && ly < fy)
    {
        int row = (ly - UP_HEAD) / UP_CELL_H;
        int idx = g_unitPage * UNIT_PAGE_SIZE + row;
        if (idx >= 0 && idx < g_unitDefCount) g_unitHover = idx;
    }

    bool down = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0;
    static bool s_prevDown = false;
    if (down && !s_prevDown)
    {
        if (g_unitHoverBtn == 0) { if (g_unitPage > 0) --g_unitPage; }
        else if (g_unitHoverBtn == 1) { if (g_unitPage + 1 < UnitPageCount()) ++g_unitPage; }
        else if (g_unitHoverBtn >= 2) g_unitLane = g_unitHoverBtn - 2;
        else if (g_unitHover >= 0)
        {
            UnitDef* u = &g_unitDefs[g_unitHover];
            float nectar = NectarNow();
            bool poor = (nectar >= 0.0f && u->price > nectar);
            if (u->locked) { Log("[unit] %s locked", u->name); }
            else if (poor) { Log("[unit] %s: nectar %.0f < price %.0f", u->name, nectar, u->price); }
            else if (u->cd <= 0.0f && g_pendCount == 0)
            {
                strcpy_s(g_pendName, u->name);
                g_pendCount = 1;
                g_pendFaction = 0;
                g_pendLane = g_unitLane;
                u->cd = (u->reload > 0.5f) ? u->reload : 0.5f;
                g_unitPanelCost += u->price;
                if (nectar >= 0.0f) NectarSpend(u->price);
                Log("[unit] spawn %s price %.0f lane %d nectar %.0f->%.0f",
                    u->name, u->price, g_unitLane, nectar, nectar - u->price);
            }
        }
    }
    s_prevDown = down;
}

static void LoadUnitIcons(IDirect3DDevice9* dev)
{
    static bool done = false;
    if (done) return;
    done = true;

    char base[MAX_PATH];
    GetModuleFileNameA(nullptr, base, MAX_PATH);
    char* slash = strrchr(base, '\\');
    if (slash) *(slash + 1) = 0;

    int n = 0;
    for (int i = 0; i < g_unitDefCount; ++i)
    {
        if (!g_unitDefs[i].iconPath[0]) continue;
        char path[MAX_PATH];
        sprintf_s(path, "%sdata\\textures\\%s.vtx", base, g_unitDefs[i].iconPath);
        g_unitDefs[i].icon = LoadVtx(dev, path);
        if (g_unitDefs[i].icon) ++n;
    }
    Log("[unit] icons loaded %d/%d", n, g_unitDefCount);

}

static void UnitPanelDraw(IDirect3DDevice9* dev, int vpW, int vpH)
{
    if (!g_unitPanel || !g_vs || !g_ps || !g_fontTex) return;
    LoadUnitIcons(dev);

    int px = (vpW - UP_W) / 2 + g_unitOffX;
    int py = 16 + g_unitOffY;
    ClampPanel(vpW, vpH, &px, &py, UP_W, UnitPanelH());
    g_unitX = px; g_unitY = py; g_unitW = UP_W; g_unitH = UnitPanelH();
    int panelH = UnitPanelH();

    float c0[4] = { 2.0f / (float)vpW, -2.0f / (float)vpH, -1.0f, 1.0f };
    float c1[4] = { 0.f, 1.f, 0.f, 0.f };
    float c2[4] = { 0.3333f, 0.3333f, 0.3333f, 0.f };

    dev->SetVertexShader(nullptr);
    dev->SetPixelShader(nullptr);
    dev->SetTexture(0, nullptr);
    dev->SetFVF(OV_FVF);

    DrawBox(dev, px, py, UP_W, panelH, 0xEE0E1218);

    for (int r = 0; r < UP_ROWS; ++r)
    {
        int idx = g_unitPage * UNIT_PAGE_SIZE + r;
        if (idx >= g_unitDefCount) break;
        int y = py + UP_HEAD + r * UP_CELL_H;
        DWORD bg = (idx == g_unitHover) ? 0xFF3C7AD0 : 0xFF243040;
        float nv2 = NectarNow();
        if (g_unitDefs[idx].locked) bg = 0xFF171B22;
        else if (nv2 >= 0.0f && g_unitDefs[idx].price > nv2) bg = 0xFF2A2018;
        else if (g_unitDefs[idx].cd > 0.0f) bg = 0xFF3A2020;
        DrawBox(dev, px + 8, y + 4, UP_W - 16, UP_CELL_H - 8, bg);
    }

    int fy = py + UP_HEAD + UP_ROWS * UP_CELL_H;
    DrawBox(dev, px + 10, fy + 4, 76, 26, (g_unitHoverBtn == 0) ? 0xFF3C7AD0 : 0xFF2A3648);
    DrawBox(dev, px + 94, fy + 4, 76, 26, (g_unitHoverBtn == 1) ? 0xFF3C7AD0 : 0xFF2A3648);
    for (int i = 0; i < UNIT_LANES; ++i)
    {
        DWORD bc = (g_unitLane == i) ? 0xFF4C9A64 :
                   ((g_unitHoverBtn == 2 + i) ? 0xFF3C7AD0 : 0xFF2A3648);
        DrawBox(dev, px + 196 + i * 44, fy + 4, 38, 26, bc);
    }

    // 图标（精灵着色器）
    dev->SetVertexShader(g_vs);
    dev->SetVertexShaderConstantF(0, c0, 1);
    dev->SetVertexShaderConstantF(1, c1, 1);
    for (int r = 0; r < UP_ROWS; ++r)
    {
        int idx = g_unitPage * UNIT_PAGE_SIZE + r;
        if (idx >= g_unitDefCount) break;
        UnitDef* u = &g_unitDefs[idx];
        if (!u->icon) continue;
        int y = py + UP_HEAD + r * UP_CELL_H;
        DrawSprite(dev, u->icon, px + 12, y + 10, 96, 96, 0xFFFFFFFF);
    }

    dev->SetVertexShader(g_vs);
    dev->SetPixelShader(g_ps);
    dev->SetVertexShaderConstantF(0, c0, 1);
    dev->SetVertexShaderConstantF(1, c1, 1);
    dev->SetPixelShaderConstantF(2, c2, 1);
    dev->SetTexture(0, g_fontTex);

    char head[128];
    float nvNow = NectarNow();
    if (nvNow >= 0.0f) sprintf_s(head, "  %d/%d  n=%.0f  cost %.0f", g_unitPage + 1, UnitPageCount(), nvNow, g_unitPanelCost);
    else               sprintf_s(head, "  %d/%d  n=?  cost %.0f", g_unitPage + 1, UnitPageCount(), g_unitPanelCost);
    DrawStr(dev, px + 10 + 4 * CJK_CELL, py + 8, head, 0xFF66FF88);

    for (int r = 0; r < UP_ROWS; ++r)
    {
        int idx = g_unitPage * UNIT_PAGE_SIZE + r;
        if (idx >= g_unitDefCount) break;
        int y = py + UP_HEAD + r * UP_CELL_H + 6;
        UnitDef* u = &g_unitDefs[idx];

        if (u->cn[0]) DrawStrCN(dev, px + 120, y - 8, u->cn, 0xFFDDEEFF);
        else          DrawStr(dev, px + 120, y, u->name, 0xFFDDEEFF);

        wchar_t line2[96];
        swprintf_s(line2, L"生命%.0f 速度%.0f 攻击%.1f", u->hp, u->speed,
                   (u->melee > u->special) ? u->melee : u->special);
        DrawTextW(dev, px + 120, y + 40, line2, 0xFF9FB6CE);

        char price[32];
        sprintf_s(price, "%.0f", u->price);
        DrawStr(dev, px + UP_W - 54, y, price, 0xFFFFD060);

        if (u->cd > 0.0f)
        {
            char cds[32];
            sprintf_s(cds, "%.1fs", u->cd);
            DrawStr(dev, px + UP_W - 110, y, cds, 0xFFFF8060);
        }
    }

    DrawStrCN(dev, px + 12, fy + 2, L"上一页", 0xFFDDE6F0);
    DrawStrCN(dev, px + 96, fy + 2, L"下一页", 0xFFDDE6F0);
    for (int i = 0; i < UNIT_LANES; ++i)
    {
        char lb[8];
        sprintf_s(lb, "%d", i);
        DrawStr(dev, px + 196 + i * 44 + 15, fy + 6, lb, 0xFFFFFFFF);
    }
}

// ---------------------------------------------------------------- 作弊面板
struct PanelBtn { const char* label; int action; int x, y, w, h; };
struct PanelSlider { const char* label; int id; int x, y, w; float minV, maxV; };

static int g_panelX = 0, g_panelY = 0, g_panelW = 486, g_panelH = 540;

// ---- 面板拖动 ----

static const PanelBtn g_btns[] = {
    { "Kill Foes",    1,  14, 168, 220, 42 },
    { "Heal All",    12, 250, 168, 220, 42 },
    { "HP 5000",      2,  14, 218, 220, 42 },
    { "HP 100",       3, 250, 218, 220, 42 },
    { "AutoRevive",   9,  14, 268, 220, 42 },
    { "AR Off",      10, 250, 268, 220, 42 },
    { "Rescan",      11,  14, 318, 220, 42 },
    { "God Mode",     6, 250, 318, 220, 42 },
    { "RESET ALL",   13,  14, 368, 456, 42 },
    { "Aura Vis",    14,  14, 418, 456, 42 },
};

// 面板按钮的中文标签（顺序与 g_btns 一致）
static const int g_btnCount = sizeof(g_btns) / sizeof(g_btns[0]);

static const PanelSlider g_sliders[] = {
    { "Damage", 1,  14, 100, 456, 0.0f, 10.0f },
    { "Speed",  2,  14,  60, 456, 0.2f,  5.0f },
};
static const int g_sliderCount = sizeof(g_sliders) / sizeof(g_sliders[0]);


static void EnsureScan()
{
    if (g_foundCount == 0) ScanUnits();
}

static void RunAction(int action)
{
    switch (action)
    {
    case 1:  EnsureScan(); CmdKillSide(1);
             sprintf_s(g_panelMsg, "killed enemies (units=%d)", g_foundCount); break;
    case 2:  EnsureScan(); CmdSetMax(5000.0f, 0);
             sprintf_s(g_panelMsg, "my max hp 5000"); break;
    case 3:  EnsureScan(); CmdSetMax(100.0f, 0);
             sprintf_s(g_panelMsg, "my max hp 100"); break;
    case 6:  g_dmgMul = (g_dmgMul > 0.01f) ? 0.0f : 1.0f;
             sprintf_s(g_panelMsg, g_dmgMul < 0.01f ? "god mode ON" : "god mode OFF"); break;
    case 9:  EnsureScan(); g_autoRevive = 1;
             sprintf_s(g_panelMsg, "autorevive on"); break;
    case 10: g_autoRevive = -1;
             sprintf_s(g_panelMsg, "autorevive off"); break;
    case 11: ScanUnits();
             sprintf_s(g_panelMsg, "rescanned: %d units", g_foundCount); break;
    case 13:   // 全部重置
        g_dmgMul = 1.0f;
        g_speed = 1.0f;
        g_lifesteal = 0.0f;
        g_critChance = 0.0f;
        g_critMult = 2.0f;
        g_autoRevive = -1;
        g_dmgAccum = 0.0f;
        g_healTotal = 0.0f;
        g_healHits = 0;
        g_healLogs = 0;
        g_keepRunning = false;
        RebaseTick();
        sprintf_s(g_panelMsg, "RESET ALL: dmg/speed/lifesteal/crit/autorevive");
        Log("[panel] RESET ALL");
        break;
    case 14:
        g_auraVis = !g_auraVis;
        sprintf_s(g_panelMsg, "aura range %s", g_auraVis ? "ON" : "OFF");
        Log("[panel] aura vis %d", (int)g_auraVis);
        break;
    case 12: EnsureScan();
             for (int i = 0; i < g_foundCount; ++i)
             {
                 BYTE* p = (BYTE*)g_found[i];
                 *(float*)(p + 0x440) = *(float*)(p + 0x3EC);
             }
             sprintf_s(g_panelMsg, "healed %d units", g_foundCount); break;
    }
    Log("[panel] %s", g_panelMsg);
}

static float SliderValue(int id)
{
    if (id == 1) return g_dmgMul;
    return g_speed;
}

static void SliderSet(int id, float v)
{
    if (id == 1) { g_dmgMul = v; return; }
    if (fabsf(v - g_speed) < 0.02f) return;   // 防抖，避免每帧重设
    RebaseSpeed(v);
}

static HWND FindOwnWindow()
{
    static HWND s_wnd = nullptr;
    if (s_wnd && IsWindow(s_wnd)) return s_wnd;
    struct Ctx { DWORD pid; HWND found; } ctx = { GetCurrentProcessId(), nullptr };
    EnumWindows([](HWND h, LPARAM lp) -> BOOL {
        DWORD wpid = 0;
        GetWindowThreadProcessId(h, &wpid);
        Ctx* c = (Ctx*)lp;
        if (wpid == c->pid && IsWindowVisible(h) && GetWindow(h, GW_OWNER) == nullptr)
        {
            RECT r; GetClientRect(h, &r);
            if (r.right > 200 && r.bottom > 200) { c->found = h; return FALSE; }
        }
        return TRUE;
    }, (LPARAM)&ctx);
    s_wnd = ctx.found;
    return s_wnd;
}

static bool GetClientCursor(int* cx, int* cy)
{
    HWND w = FindOwnWindow();
    if (!w) return false;
    POINT p;
    if (!GetCursorPos(&p)) return false;
    ScreenToClient(w, &p);
    *cx = p.x; *cy = p.y;
    return true;
}

static void UpdateMouse()
{
    if (GetAsyncKeyState(VK_F6) & 1)
    {
        g_panelOpen = !g_panelOpen;
        Log("[panel] %s", g_panelOpen ? "on" : "off");
    }

    // ---- 面板拖动（标题栏按住拖）----
    {
        int mx = 0, my = 0;
        bool have = GetClientCursor(&mx, &my);
        bool down = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0;

        if (have && down && !g_mouseDown)
        {
            // 作弊面板标题栏（顶部 28px）
            if (g_panelOpen &&
                mx >= g_panelX && mx < g_panelX + g_panelW &&
                my >= g_panelY && my < g_panelY + 28)
            {
                g_dragPanel = 1;
                g_dragLastX = mx; g_dragLastY = my;
                Log("[panel] drag start (cheat)");
            }
            // 单位面板标题栏
            else if (g_unitPanel && g_unitW > 0 &&
                     mx >= g_unitX && mx < g_unitX + g_unitW &&
                     my >= g_unitY && my < g_unitY + 30)
            {
                g_dragPanel = 2;
                g_dragLastX = mx; g_dragLastY = my;
                Log("[panel] drag start (unit)");
            }
            // 控制台标题栏
            else if (g_consoleOpen && g_consoleW > 0 &&
                     mx >= g_consoleX && mx < g_consoleX + g_consoleW &&
                     my >= g_consoleY && my < g_consoleY + 30)
            {
                g_dragPanel = 3;
                g_dragLastX = mx; g_dragLastY = my;
                Log("[panel] drag start (console)");
            }
        }

        if (!down) g_dragPanel = 0;

        if (have && g_dragPanel && down)
        {
            int dx = mx - g_dragLastX, dy = my - g_dragLastY;
            if (g_dragPanel == 1)      { g_cheatOffX   += dx; g_cheatOffY   += dy; }
            else if (g_dragPanel == 2) { g_unitOffX    += dx; g_unitOffY    += dy; }
            else if (g_dragPanel == 3) { g_consoleOffX += dx; g_consoleOffY += dy; }
            g_dragLastX = mx; g_dragLastY = my;
        }
    }

    if (!g_panelOpen) { g_hoverBtn = -1; g_dragSlider = -1; return; }

    int cx = 0, cy = 0;
    if (!GetClientCursor(&cx, &cy)) return;

    int lx = cx - g_panelX, ly = cy - g_panelY;
    bool down = (GetAsyncKeyState(VK_LBUTTON) & 0x8000) != 0;

    // 滑条：按下即开始拖动
    if (down && !g_mouseDown)
    {
        for (int i = 0; i < g_sliderCount; ++i)
        {
            const PanelSlider& sl = g_sliders[i];
            if (lx >= sl.x && lx < sl.x + sl.w && ly >= sl.y - 6 && ly < sl.y + 34)
            {
                g_dragSlider = i;
                break;
            }
        }
    }
    if (!down) g_dragSlider = -1;

    if (g_dragSlider >= 0)
    {
        const PanelSlider& sl = g_sliders[g_dragSlider];
        float t = (float)(lx - sl.x) / (float)sl.w;
        if (t < 0.f) t = 0.f;
        if (t > 1.f) t = 1.f;
        float v = sl.minV + t * (sl.maxV - sl.minV);
        SliderSet(sl.id, v);
        sprintf_s(g_panelMsg, "%s = %.2f", sl.label, v);
    }

    // 按钮
    g_hoverBtn = -1;
    for (int i = 0; i < g_btnCount; ++i)
    {
        const PanelBtn& b = g_btns[i];
        if (lx >= b.x && lx < b.x + b.w && ly >= b.y && ly < b.y + b.h) { g_hoverBtn = i; break; }
    }
    if (down && !g_mouseDown && g_hoverBtn >= 0) RunAction(g_btns[g_hoverBtn].action);

    g_mouseDown = down;
}

static void DrawCheatPanel(IDirect3DDevice9* dev, int vpW, int vpH)
{
    if (!g_panelOpen || !g_vs || !g_ps || !g_fontTex) return;

    // 默认右上角，可拖动（偏移量叠加），并限制在窗口内
    if (g_panelW > vpW - 24) g_panelW = vpW - 24;
    if (g_panelH > vpH - 24) g_panelH = vpH - 24;
    g_panelX = vpW - g_panelW - 16 + g_cheatOffX;
    g_panelY = 16 + g_cheatOffY;
    ClampPanel(vpW, vpH, &g_panelX, &g_panelY, g_panelW, g_panelH);

    float c0[4] = { 2.0f / (float)vpW, -2.0f / (float)vpH, -1.0f, 1.0f };
    float c1[4] = { 0.f, 1.f, 0.f, 0.f };
    float c2[4] = { 0.3333f, 0.3333f, 0.3333f, 0.f };

    // ---- 底板 / 按钮 / 滑条：固定管线 ----
    dev->SetVertexShader(nullptr);
    dev->SetPixelShader(nullptr);
    dev->SetTexture(0, nullptr);
    dev->SetFVF(OV_FVF);

    DrawBox(dev, g_panelX, g_panelY, g_panelW, g_panelH, 0xE6101018);

    for (int i = 0; i < g_btnCount; ++i)
    {
        const PanelBtn& b = g_btns[i];
        DWORD bg = (i == g_hoverBtn) ? 0xFF3C7AD0 : 0xFF243040;
        DrawBox(dev, g_panelX + b.x, g_panelY + b.y, b.w, b.h, bg);
    }

    for (int i = 0; i < g_sliderCount; ++i)
    {
        const PanelSlider& sl = g_sliders[i];
        float v = SliderValue(sl.id);
        float t = (v - sl.minV) / (sl.maxV - sl.minV);
        if (t < 0.f) t = 0.f;
        if (t > 1.f) t = 1.f;

        DrawBox(dev, g_panelX + sl.x, g_panelY + sl.y + 22, sl.w, 8, 0xFF404A5A);      // 轨道
        DrawBox(dev, g_panelX + sl.x, g_panelY + sl.y + 22,
                (int)(sl.w * t), 8, 0xFF58A0E8);                                        // 已填充
        DrawBox(dev, g_panelX + sl.x + (int)(sl.w * t) - 7, g_panelY + sl.y + 16,
                14, 20, 0xFFE8F0FF);                                                    // 滑块
    }

    // ---- 文字：着色器 ----
    dev->SetVertexShader(g_vs);
    dev->SetPixelShader(g_ps);
    dev->SetVertexShaderConstantF(0, c0, 1);
    dev->SetVertexShaderConstantF(1, c1, 1);
    dev->SetPixelShaderConstantF(2, c2, 1);
    dev->SetTexture(0, g_fontTex);

    DrawTextW(dev, g_panelX + 14, g_panelY + 8, L"作弊面板   F6", 0xFF66FF88);

    // 实时状态行
    wchar_t st[160];
    swprintf_s(st, L"单位 %d     自动复活 %s", g_foundCount,
               (g_autoRevive >= 0) ? L"开" : L"关");
    DrawTextW(dev, g_panelX + 14, g_panelY + 34, st, 0xFFB8C8E0);

    for (int i = 0; i < g_sliderCount; ++i)
    {
        const PanelSlider& sl = g_sliders[i];
        wchar_t lab[64];
        swprintf_s(lab, L"%s  %.2f",
                   (sl.id == 1) ? L"伤害" : L"速度", SliderValue(sl.id));
        DrawTextW(dev, g_panelX + sl.x, g_panelY + sl.y - 4, lab, 0xFFDDE6F0);
    }

    for (int i = 0; i < g_btnCount; ++i)
    {
        const PanelBtn& b = g_btns[i];
        DWORD bc = (i == g_hoverBtn) ? 0xFFFFFFFF : 0xFFDDE6F0;
        if (i < g_btnCNCount) DrawTextW(dev, g_panelX + b.x + 14, g_panelY + b.y + 9, g_btnCN[i], bc);
        else                  DrawStr(dev, g_panelX + b.x + 14, g_panelY + b.y + 9, b.label, bc);
    }

    if (g_panelMsg[0])
        DrawStr(dev, g_panelX + 14, g_panelY + g_panelH - 30, g_panelMsg, 0xFFFFFF66);
}


// ---------------------------------------------------------------- 导出
static HMODULE RealD3D9()
{
    static HMODULE real = nullptr;
    if (real) return real;
    char path[MAX_PATH];
    GetSystemDirectoryA(path, MAX_PATH);
    strcat_s(path, "\\d3d9.dll");
    real = LoadLibraryA(path);
    return real;
}

extern "C" void* __stdcall BB_Direct3DCreate9(unsigned sdk)
{
    Log("[d3d9] Direct3DCreate9 sdk=%u", sdk);
    HMODULE real = RealD3D9();
    if (!real) return nullptr;
    if (!g_realCreate9) g_realCreate9 = (PFN_CREATE9)GetProcAddress(real, "Direct3DCreate9");
    if (!g_realCreate9) return nullptr;
    IDirect3D9* p = g_realCreate9(sdk);
    HookD3D9(p);
    return p;
}

extern "C" long __stdcall BB_Direct3DCreate9Ex(unsigned sdk, void** out)
{
    Log("[d3d9] Direct3DCreate9Ex sdk=%u", sdk);
    HMODULE real = RealD3D9();
    if (!real) return -1;
    PFN_CREATE9EX fn = (PFN_CREATE9EX)GetProcAddress(real, "Direct3DCreate9Ex");
    if (!fn) return -1;
    IDirect3D9Ex* ex = nullptr;
    HRESULT hr = fn(sdk, &ex);
    if (SUCCEEDED(hr) && out) *out = ex;
    return hr;
}

BOOL WINAPI DllMain(HINSTANCE, DWORD reason, LPVOID)
{
    if (reason == DLL_PROCESS_ATTACH)
    {
        DisableThreadLibraryCalls(nullptr);
        Log("[dll] attached");
        SetUnhandledExceptionFilter(CrashHandler);
    }
    return TRUE;
}
