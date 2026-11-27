/* Galaxydog-PS5-Builder.exe: el inicio de la carpeta portátil del builder (Windows).

   Abre una consola y corre python\python.exe -I -u app\galaxydog.py --pausa <argumentos>, los dos junto a este .exe;
   espera y devuelve su código. Sin instalador: no escribe nada fuera de su carpeta.
   Lo compila ps5/builder/windows/empaquetar.py con mingw (-municode -static). */
#include <windows.h>
#include <wchar.h>

int wmain(int argc, wchar_t **argv) {
    static wchar_t aqui[32768], cmd[32768 + 1024];
    DWORD n = GetModuleFileNameW(NULL, aqui, 32768);
    if (!n || n >= 32768) return 2;
    wchar_t *barra = wcsrchr(aqui, L'\\');
    if (!barra) return 2;
    *barra = 0;
    SetConsoleOutputCP(CP_UTF8);
    SetConsoleCP(CP_UTF8);
    SetConsoleTitleW(L"Galaxydog PS5 Builder - StarFox Remake PS5");
    /* (los argumentos tal cual vienen, después del nombre del programa) */
    const wchar_t *linea = GetCommandLineW(), *resto = linea;
    if (*resto == L'"') { resto++; while (*resto && *resto != L'"') resto++; if (*resto) resto++; }
    else { while (*resto && *resto != L' ' && *resto != L'\t') resto++; }
    _snwprintf(cmd, sizeof cmd / sizeof *cmd, L"\"%ls\\python\\python.exe\" -I -u \"%ls\\app\\galaxydog.py\" --pausa%ls",
               aqui, aqui, resto);
    (void)argc, (void)argv;
    STARTUPINFOW si = {sizeof si};
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(NULL, cmd, NULL, NULL, TRUE, 0, NULL, aqui, &si, &pi)) {
        MessageBoxW(NULL, L"No arrancó el Python del builder. Descomprime la carpeta Galaxydog-PS5-Builder completa y abre "
                    L"Galaxydog-PS5-Builder.exe desde adentro de ella.", L"Galaxydog PS5 Builder", MB_ICONERROR);
        return 2;
    }
    DWORD codigo = 0;
    WaitForSingleObject(pi.hProcess, INFINITE);
    GetExitCodeProcess(pi.hProcess, &codigo);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)codigo;
}
