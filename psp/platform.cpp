// SPDX-License-Identifier: GPL-2.0-only
#define SDL_MAIN_HANDLED
#include <SDL.h>
#include <pspkernel.h>
#include <pspctrl.h>
#include <pspdebug.h>
#include <pspdisplay.h>
#include <pspgu.h>
#include <pspge.h>
#include <psppower.h>
#include <unistd.h>
#include <sys/stat.h>
#include <cstdio>
#include <malloc.h>
#include <cmath>
#include <cstdarg>
#include <cstring>
#include "platform.h"
#ifdef POSTAL_STREET_TEST
#include "street.h"
#define POSTAL_LOG "ms0:/PSP/GAME/POSTALQA/street.log"
#else
#define POSTAL_LOG "postal.log"
#endif

PSP_MODULE_INFO("POSTAL", PSP_MODULE_USER, 1, 0);
PSP_MAIN_THREAD_ATTR(PSP_THREAD_ATTR_USER | PSP_THREAD_ATTR_VFPU);
PSP_MAIN_THREAD_STACK_SIZE_KB(1024);
PSP_HEAP_SIZE_KB(-3072);

static volatile bool exiting;
static int onExit(int, int, void *) {
    exiting = true;
    return 0;
}
static int callbacks(SceSize, void *) {
    int cb = sceKernelCreateCallback("POSTAL exit", onExit, nullptr);
    sceKernelRegisterExitCallback(cb);
    sceKernelSleepThreadCB();
    return 0;
}

void postalLog(const char *fmt, ...) {
    char msg[512];
    va_list args;
    va_start(args,fmt);
    vsnprintf(msg,sizeof(msg),fmt,args);
    va_end(args);
    FILE *log = fopen(POSTAL_LOG,"a");
    if (log) {
        fprintf(log,"%9u %s\n",unsigned(sceKernelGetSystemTimeLow()/1000),msg);
        fclose(log);
    }
}

bool postalLowMemory() {
    return mallinfo().uordblks > 40*1024*1024;
}
void postalMemory(const char *stage) {
    const struct mallinfo heap = mallinfo();
    postalLog("%s: used=%u KiB arena=%u KiB",stage,
              unsigned(heap.uordblks/1024),unsigned(heap.arena/1024));
}

// Write in the same directory. FAT cannot be assumed to support renaming
// over an existing file. Keep the original until the new name is in place.
static bool backupName(const char *destination, char (&backup)[544]) {
    int n = snprintf(backup,sizeof(backup),"%s.pspbak",destination);
    return n > 0 && size_t(n) < sizeof(backup);
}
static bool exists(const char *path) {
    struct stat st;
    return stat(path,&st)==0;
}
void postalRecover(const char *destination) {
    char backup[544];
    if (backupName(destination,backup) && !exists(destination) && exists(backup))
        postalLog("Restore %s: %d",destination,rename(backup,destination));
}
bool postalReplace(const char *temporary, const char *destination) {
    char backup[544];
    if (!backupName(destination,backup)) return false;
    postalRecover(destination);
    bool original = exists(destination);
    if (original) {
        if (exists(backup) && remove(backup)!=0) return false;
        if (rename(destination,backup)!=0) return false;
    }
    if (rename(temporary,destination)!=0) {
        if (original) postalRecover(destination);
        return false;
    }
    if (original) remove(backup);
    return true;
}

extern "C" int SDL_main(int, char **);
int main(int argc, char **argv) {
    char path[512];
    if (argc && argv[0] && strlen(argv[0]) < sizeof(path)) {
        strcpy(path,argv[0]);
        char *slash = strrchr(path,'/');
        if (slash) { *slash = 0; chdir(path); }
    }
#ifdef POSTAL_STREET_TEST
    if (chdir("ms0:/PSP/GAME/POSTAL") != 0) {
        postalLog("Cannot find ms0:/PSP/GAME/POSTAL");
        sceKernelExitGame();
        return 1;
    }
    streetBegin();
#else
    mkdir("savegame",0777);
    FILE *log = fopen(POSTAL_LOG,"w");
    if (log) fclose(log);
#endif
    postalLog("POSTAL PSP, cwd %s",getcwd(path,sizeof(path)) ? path : "?");
#ifndef POSTAL_STREET_TEST
    postalRecover("POSTAL.INI");
    for (int i=0; i<10; ++i) {
        char slot[32];
        snprintf(slot,sizeof(slot),"savegame/%d.gme",i);
        postalRecover(slot);
    }
#endif
    int thread = sceKernelCreateThread("POSTAL callbacks",callbacks,0x11,4096,0,nullptr);
    if (thread >= 0) sceKernelStartThread(thread,0,nullptr);
    sceCtrlSetSamplingCycle(0);
    sceCtrlSetSamplingMode(PSP_CTRL_MODE_ANALOG);
    scePowerSetClockFrequency(333,333,166);
    // Check the local data before SDL starts. No error dialog depends on SDL video.
    const char *required[] = {
        "POSTAL.INI", "res/res.sak", "res/game/game.sak", "res/shell/shell.sak",
        "res/game/22050_16.sak", "res/levels/postal plus realms.ini", "res/cutscene/abstract.bmp", "title/logo2.bmp"
    };
    for (const char *name : required) {
        FILE *test = fopen(name,"rb");
        if (!test) {
            char message[256];
            snprintf(message, sizeof(message),
                     "Missing file\n%s\n\n"
                     "Use psp/stage.py on your computer to prepare\n"
                     "the Steam data. Copy the complete POSTAL folder\n"
                     "to PSP/GAME on the Memory Stick.",name);
            postalLog("Missing file: %s",name);
            postalDialog("POSTAL  /  Game data required",message,"Exit");
            sceKernelExitGame();
            return 1;
        }
        fclose(test);
    }
    SDL_SetMainReady();
    char program[] = "POSTAL", local[] = "--nohomedir";
    char *params[] = {program,local,nullptr};
    int result = SDL_main(2,params);
#ifdef POSTAL_STREET_TEST
    streetEnd();
#endif
    postalLog("Exit %d",result);
    sceKernelExitGame();
    return result;
}

// Use RSPiX's indexed surface as a pair of GE textures with a shared pitch.
// GU textures are limited to 512 texels along either axis.
static unsigned int commands[4096] __attribute__((aligned(64)));
static unsigned int colors[256] __attribute__((aligned(64)));
static uint8_t pixels[848*512+512] __attribute__((aligned(64)));
static int pitch, rows;
static bool active;
uint8_t *postalVideoInit(int w,int h) {
    postalLog("Video %dx%d indexed -> 480x272",w,h);
    if (w < 512 || w > 848 || (w & 15) || h > 512 || h <= 0) return nullptr;
    pitch = w;
    rows = h;
    memset(pixels,0,sizeof(pixels));
    if (!active) {
        sceGuInit();
        sceGuStart(GU_DIRECT,commands);
        sceGuDrawBuffer(GU_PSM_8888,nullptr,512);
        sceGuDispBuffer(480,272,(void *)(512*272*4),512);
        sceGuOffset(2048-240,2048-136);
        sceGuViewport(2048,2048,480,272);
        sceGuScissor(0,0,480,272);
        sceGuEnable(GU_SCISSOR_TEST);
        sceGuDisable(GU_DEPTH_TEST);
        sceGuEnable(GU_TEXTURE_2D);
        sceGuTexMode(GU_PSM_T8,0,0,GU_FALSE);
        sceGuTexFunc(GU_TFX_REPLACE,GU_TCC_RGB);
        sceGuTexFilter(GU_LINEAR,GU_LINEAR);
        sceGuTexWrap(GU_CLAMP,GU_CLAMP);
        sceGuFinish();
        sceGuSync(0,0);
        sceDisplayWaitVblankStart();
        sceGuDisplay(GU_TRUE);
        active = true;
    }
    return pixels;
}

static volatile unsigned videoFrames, gameFrames;
static bool isPlaying();
void postalPresent(const void *palette) {
    if (!active) return;
    const uint8_t *c = static_cast<const uint8_t *>(palette);
    for (int i = 0; i < 256; ++i, c+=4)
        colors[i] = GU_RGBA(c[2],c[1],c[0],255);
    sceKernelDcacheWritebackRange(colors,sizeof(colors));
    sceKernelDcacheWritebackRange(pixels,pitch*rows);
    sceGuStart(GU_DIRECT,commands);
    sceGuClutMode(GU_PSM_8888,0,255,0);
    sceGuClutLoad(32,colors);
    sceGuTexFlush();
    struct Vertex { short u,v,x,y,z; };
    for (int i=0;i<2;++i) {
        int base = i ? pitch-512 : 0;
        sceGuTexImage(0,512,512,pitch,pixels+base);
        auto v = static_cast<Vertex *>(sceGuGetMemory(2*sizeof(Vertex)));
        v[0] = {short(i*pitch/2-base),0,short(i*240),0,0};
        v[1] = {short((i+1)*pitch/2-base),short(rows),short((i+1)*240),272,0};
        sceGuDrawArray(GU_SPRITES,GU_TEXTURE_16BIT|GU_VERTEX_16BIT|GU_TRANSFORM_2D,2,nullptr,v);
    }
    sceGuFinish();
    sceGuSync(0,0);
    // Gameplay uses at least two display refreshes per frame (~29.97 fps).
    // Count refreshes spent rendering, so slow frames incur no extra wait.
    static unsigned lastSwap;
    static bool wasPlaying;
    const bool playing = isPlaying();
    sceDisplayWaitVblankStart();
    if (playing && wasPlaying && sceDisplayGetVcount() - lastSwap < 2u)
        sceDisplayWaitVblankStart();
    sceGuSwapBuffers();
    lastSwap = sceDisplayGetVcount();
    wasPlaying = playing;
    ++videoFrames;
    if (playing) ++gameFrames;
#ifdef POSTAL_STREET_TEST
    streetFrame(pixels, colors, pitch, rows, videoFrames, gameFrames, postalGetMode());
#endif
}
void postalVideoStop() {
    if (active) sceGuTerm();
    active = false;
}

extern void Key_Event(SDL_Event *);
extern void rspSetQuitStatus(int16_t);
static void key(SDL_Keycode code,bool down) {
    SDL_Event ev = {};
    ev.type = down ? SDL_KEYDOWN : SDL_KEYUP;
    ev.key.keysym.sym = code;
    Key_Event(&ev);
}
static PostalMode mode;
PostalMode postalGetMode() { return mode; }
static bool isPlaying() { return mode == PostalMode::Play; }
static unsigned previous, blocked;
static double moveSpeed, moveAngle, fireAngle;
static bool firing;
struct Binding { unsigned mask; SDL_Keycode code; };
static const Binding menuKeys[] = {
    {PSP_CTRL_UP,SDLK_UP}, {PSP_CTRL_DOWN,SDLK_DOWN},
    {PSP_CTRL_LEFT,SDLK_LEFT}, {PSP_CTRL_RIGHT,SDLK_RIGHT},
    {PSP_CTRL_CROSS,SDLK_RETURN}, {PSP_CTRL_CIRCLE|PSP_CTRL_START,SDLK_ESCAPE},
};
static const Binding liveKeys[] = {
    {PSP_CTRL_LTRIGGER,SDLK_f}, {PSP_CTRL_RTRIGGER,SDLK_LCTRL},
    {PSP_CTRL_LEFT,SDLK_LEFTBRACKET}, {PSP_CTRL_RIGHT,SDLK_RIGHTBRACKET},
    {PSP_CTRL_UP,SDLK_x}, {PSP_CTRL_DOWN,SDLK_LSHIFT},
    {PSP_CTRL_SELECT,SDLK_F1}, {PSP_CTRL_START,SDLK_ESCAPE}
};
static const Binding deadKeys[] = {
    {PSP_CTRL_CROSS,SDLK_SPACE}, {PSP_CTRL_START,SDLK_ESCAPE}
};

template <size_t N> static void dispatch(const Binding (&map)[N],unsigned now) {
    for (const auto &entry : map) {
        bool down = (now & entry.mask) != 0;
        if (down != ((previous & entry.mask) != 0))
            key(entry.code,down);
    }
}
static void dispatch(unsigned now) {
    if (mode == PostalMode::Play) dispatch(liveKeys,now);
    else if (mode == PostalMode::Dead) dispatch(deadKeys,now);
    else dispatch(menuKeys,now);
    previous = now;
}
void postalSetMode(PostalMode next) {
    if (mode == next) return;
    // A button held across a transition must not select the next menu item.
    blocked |= previous;
    dispatch(0);
    moveSpeed = 0;
    firing = false;
    mode = next;
}
void postalMove(double *speed, double *angle) {
    *speed = moveSpeed;
    *angle = moveAngle;
}
bool postalAim(double *angle) {
    *angle = fireAngle;
    return firing;
}

void postalPoll() {
    if (exiting) rspSetQuitStatus(1);
    SceCtrlData pad = {};
    if (sceCtrlPeekBufferPositive(&pad,1) <= 0) return;
    unsigned now = pad.Buttons;
    int x = int(pad.Lx)-128, y = 128-int(pad.Ly);
#ifdef POSTAL_STREET_TEST
    if (!exiting) streetInput(now,x,y,mode);
#endif
    if (mode == PostalMode::Menu) {
        if (x < -72) now |= PSP_CTRL_LEFT;
        if (x > 72) now |= PSP_CTRL_RIGHT;
        if (y > 72) now |= PSP_CTRL_UP;
        if (y < -72) now |= PSP_CTRL_DOWN;
    }
    blocked &= now;
    now &= ~blocked;
    if (mode == PostalMode::Play) {
        // Radial dead zone, full speed before the edge of the physical gate.
        float radius = sqrtf(float(x*x+y*y));
        moveSpeed = radius <= 30 ? 0 : (radius >= 112 ? 1 : (radius-30)/82);
        if (moveSpeed) moveAngle = atan2f(float(y),float(x))*57.2957795f;
        int dx = !!(now & PSP_CTRL_CIRCLE) - !!(now & PSP_CTRL_SQUARE);
        int dy = !!(now & PSP_CTRL_TRIANGLE) - !!(now & PSP_CTRL_CROSS);
        firing = dx || dy;
        if (firing) {
            fireAngle = dy ? dy*(90-45*dx) : (dx < 0 ? 180 : 0);
            now |= PSP_CTRL_RTRIGGER;
        }
    }
    dispatch(now);
}

// The standard SDL video subsystem is not active. Render error prompts on
// the current display surface, including errors before the first GU frame.
int postalDialog(const char *title, const char *message,
                 const char *accept, const char *cancel, const char *alternate) {
    // CPU writes to the displayed GU buffer can be invisible with buffered
    // rendering. Use spare EDRAM as a separate, uncached RGB565 text texture.
    if (!active) postalVideoInit(848,480);
    uintptr_t vram = uintptr_t(sceGeEdramGetAddr()) | 0x40000000u;
    void *text = (void *)(vram + 2*512*272*4);
    pspDebugScreenInitEx(text,PSP_DISPLAY_PIXEL_FORMAT_565,0);
    pspDebugScreenSetBackColor(0xff12100f);
    pspDebugScreenClear();
    pspDebugScreenSetTextColor(0xff85aeff);
    pspDebugScreenSetXY(3,3);
    pspDebugScreenPrintf("%.60s",title ? title : "POSTAL");
    pspDebugScreenSetTextColor(0xffe8ebee);
    int row = 6;
    while (*message && row < 28) {
        size_t n = strcspn(message,"\n");
        if (n > 61) {
            n = 61;
            while (n && message[n]!=' ') --n;
            if (!n) n=61;
        }
        pspDebugScreenSetXY(3,row++);
        pspDebugScreenPrintf("%.*s",int(n),message);
        message += n;
        if (*message=='\n' || *message==' ') ++message;
    }
    pspDebugScreenSetXY(3,30);
    pspDebugScreenSetTextColor(0xff85aeff);
    pspDebugScreenPrintf("X  %s",accept);
    if (cancel) pspDebugScreenPrintf("     O  %s",cancel);
    if (alternate) pspDebugScreenPrintf("     Square  %s",alternate);
    sceGuStart(GU_DIRECT,commands);
    sceGuTexMode(GU_PSM_5650,0,0,GU_FALSE);
    sceGuTexFlush();
    sceGuTexImage(0,512,512,512,text);
    struct Vertex { short u,v,x,y,z; };
    auto v = static_cast<Vertex *>(sceGuGetMemory(2*sizeof(Vertex)));
    v[0] = {0,0,0,0,0};
    v[1] = {480,272,480,272,0};
    sceGuDrawArray(GU_SPRITES,GU_TEXTURE_16BIT|GU_VERTEX_16BIT|GU_TRANSFORM_2D,2,nullptr,v);
    sceGuTexMode(GU_PSM_T8,0,0,GU_FALSE);
    sceGuFinish();
    sceGuSync(0,0);
    sceDisplayWaitVblankStart();
    sceGuSwapBuffers();
    SceCtrlData pad = {};
    unsigned mask = PSP_CTRL_CROSS | PSP_CTRL_CIRCLE | PSP_CTRL_SQUARE;
    bool ready = false;
    while (!exiting) {
        sceDisplayWaitVblankStart();
        if (sceCtrlPeekBufferPositive(&pad,1) <= 0) continue;
        unsigned keys = pad.Buttons & mask;
        if (!keys) ready = true;
        if (!ready || !keys) continue;
        blocked |= keys;
        if (keys & PSP_CTRL_CROSS) return 0;
        if (keys & PSP_CTRL_CIRCLE) return cancel ? 1 : 0;
        if (alternate && (keys & PSP_CTRL_SQUARE)) return 2;
    }
    return cancel ? 1 : 0;
}
