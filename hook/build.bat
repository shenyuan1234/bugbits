@echo off
setlocal
call "C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars32.bat" >nul 2>&1
cd /d E:\bugbits_hook

set SDK=E:\bugbits_hook\sdk\microsoft.windows.sdk.cpp\c\Include\10.0.28000.0
set SDKLIB=E:\bugbits_hook\sdk\microsoft.windows.sdk.cpp.x86\c

cl /nologo /O2 /MT /EHsc /W3 /GS- /utf-8 ^
   /I"%SDK%\ucrt" /I"%SDK%\um" /I"%SDK%\shared" ^
   main.cpp ^
   /link /DEF:d3d9.def /OUT:d3d9.dll /IMPLIB:bbproxy.lib /DLL /MACHINE:X86 ^
   /LIBPATH:"%SDKLIB%\um\x86" /LIBPATH:"%SDKLIB%\ucrt\x86" ^
   d3d9.lib user32.lib gdi32.lib kernel32.lib

exit /b %ERRORLEVEL%
