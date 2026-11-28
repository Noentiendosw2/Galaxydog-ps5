/* Galaxydog-PS5-Builder.exe: el inicio de la carpeta portátil del builder (Windows).

   Sin argumentos abre la ventana: python\pythonw.exe -I app\ventana.py, y termina. Con "--cli ..." corre el builder en
   una consola (python\python.exe -I -u app\galaxydog.py --pausa ...), espera y devuelve su código. Python y app\ están
   junto a este .exe. Sin instalador: no escribe nada fuera de su carpeta.
   Lo compila ps5/builder/windows/empaquetar.py con mingw (-municode -mwindows -static), como el de Longshot. */
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, PWSTR args, int show) {
    (void)inst, (void)prev, (void)show;
    static wchar_t aqui[32768], cmd[32768 + 1024];
    DWORD n = GetModuleFileNameW(NULL, aqui, 32768);
    if (!n || n >= 32768) return 2;
    wchar_t *barra = wcsrchr(aqui, L'\\');
    if (!barra) return 2;
    *barra = 0;
    const int cli = !wcsncmp(args, L"--cli", 5) && (args[5] == 0 || args[5] == L' ');
    if (cli) {
        if (!AttachConsole(ATTACH_PARENT_PROCESS)) AllocConsole();
        SetConsoleOutputCP(CP_UTF8);
        SetConsoleTitleW(L"Galaxydog PS5 Builder - StarFox Remake PS5");
        _snwprintf(cmd, sizeof cmd / sizeof *cmd, L"\"%ls\\python\\python.exe\" -I -u \"%ls\\app\\galaxydog.py\" --pausa%ls",
                   aqui, aqui, args + 5);
    } else {
        _snwprintf(cmd, sizeof cmd / sizeof *cmd, L"\"%ls\\python\\pythonw.exe\" -I \"%ls\\app\\ventana.py\" %ls", aqui, aqui, args);
    }
    STARTUPINFOW si = {sizeof si};
    PROCESS_INFORMATION pi;
    if (!CreateProcessW(NULL, cmd, NULL, NULL, cli, 0, NULL, aqui, &si, &pi)) {
        MessageBoxW(NULL, L"No arrancó el Python del builder. Descomprime la carpeta Galaxydog-PS5-Builder completa y abre "
                    L"Galaxydog-PS5-Builder.exe desde adentro de ella.", L"Galaxydog PS5 Builder", MB_ICONERROR);
        return 2;
    }
    DWORD codigo = 0;
    if (cli) {
        WaitForSingleObject(pi.hProcess, INFINITE);
        GetExitCodeProcess(pi.hProcess, &codigo);
    }
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    return (int)codigo;
}
