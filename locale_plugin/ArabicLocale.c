// ArabicLocale.asi - tiny loader plugin for the Arabic translation.
// The game picks its text language from GetUserDefaultLocaleName(). Arabic Windows (ar-*)
// is not a language the game knows, so it falls back to English. The Arabic translation
// lives in the Korean language slot, so when (and only when) the Windows locale is Arabic
// this plugin makes GetUserDefaultLocaleName() answer "ko-KR". Any other locale is passed
// through unchanged, so English and every other language behave exactly as before.
// Nothing on disk is modified: the hook only exists in memory while the game runs.
#include <windows.h>

static WCHAR g_real[LOCALE_NAME_MAX_LENGTH];

static int WINAPI Hooked_GetUserDefaultLocaleName(LPWSTR name, int cch)
{
    const WCHAR *answer = g_real;
    if ((g_real[0] == L'a' || g_real[0] == L'A') && (g_real[1] == L'r' || g_real[1] == L'R') &&
        (g_real[2] == 0 || g_real[2] == L'-'))
        answer = L"ko-KR";
    int len = lstrlenW(answer) + 1;
    if (!name || cch == 0) return len;
    if (cch < len) { SetLastError(ERROR_INSUFFICIENT_BUFFER); return 0; }
    lstrcpyW(name, answer);
    return len;
}

static void patch(void *target)
{
    // mov rax, imm64 ; jmp rax
    unsigned char code[12] = {0x48, 0xB8, 0, 0, 0, 0, 0, 0, 0, 0, 0xFF, 0xE0};
    void *dst = (void *)Hooked_GetUserDefaultLocaleName;
    memcpy(code + 2, &dst, 8);
    DWORD old;
    if (VirtualProtect(target, sizeof code, PAGE_EXECUTE_READWRITE, &old)) {
        memcpy(target, code, sizeof code);
        VirtualProtect(target, sizeof code, old, &old);
        FlushInstructionCache(GetCurrentProcess(), target, sizeof code);
    }
}

static void install(void)
{
    // remember the real locale before hooking (LCIDToLocaleName does not call the hooked function)
    if (!LCIDToLocaleName(GetUserDefaultLCID(), g_real, LOCALE_NAME_MAX_LENGTH, 0))
        lstrcpyW(g_real, L"en-US");
    const char *mods[] = {"kernel32.dll", "kernelbase.dll"};
    for (int i = 0; i < 2; i++) {
        HMODULE m = GetModuleHandleA(mods[i]);
        if (!m) continue;
        void *p = (void *)GetProcAddress(m, "GetUserDefaultLocaleName");
        if (p) patch(p);
    }
    char path[MAX_PATH]; HMODULE self = NULL;
    GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                       (LPCSTR)install, &self);
    if (GetModuleFileNameA(self, path, MAX_PATH)) {
        char *dot = path + lstrlenA(path);
        while (dot > path && *dot != '.') dot--;
        lstrcpyA(dot, ".log");
        HANDLE f = CreateFileA(path, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS, 0, NULL);
        if (f != INVALID_HANDLE_VALUE) {
            char buf[200]; DWORD w;
            int n = wsprintfA(buf, "ArabicLocale: Windows locale %ls -> game sees %ls\r\n", g_real,
                              (g_real[0] == L'a' && g_real[1] == L'r') ? L"ko-KR (Arabic translation)" : g_real);
            WriteFile(f, buf, n, &w, NULL); CloseHandle(f);
        }
    }
}

BOOL WINAPI DllMain(HINSTANCE h, DWORD reason, LPVOID r)
{
    if (reason == DLL_PROCESS_ATTACH) { DisableThreadLibraryCalls(h); install(); }
    return TRUE;
}
