// SPDX-License-Identifier: GPL-2.0-only
// Included in platform.cpp only for --street-test. No plugins or USB services.
#pragma once
#include <pspiofilemgr.h>
extern void rspSetQuitStatus(int16_t);
namespace {
struct StreetFrame {
    uint32_t tag, ms, playMs, video, game, stage, mode, buttons;
    int32_t lx, ly, level, x, z, hp, bullets, reserved;
    uint32_t rgba[256];
    uint8_t image[240][424];
};
static_assert(sizeof(StreetFrame)==102848, "Unexpected StreetFrame padding");
static StreetFrame packet __attribute__((aligned(64)));
static int capture = -1;
static bool pending, finished, optionsSeen;
static unsigned epoch, phase, since, lastFrame, lastLog, playTime, lastPlay;
static unsigned framesWritten, lastButtons;
static int lastX, lastY, levelNo, playerX, playerZ, health, fired;

unsigned clockMs() { return unsigned(sceKernelGetSystemTimeWide()/1000); }
void streetBegin() {
    epoch = clockMs();
    postalLog("PSP Test v2 SDK=%08x cpu=%d freeKiB=%u maxKiB=%u",
              unsigned(sceKernelDevkitVersion()),scePowerGetCpuClockFrequencyInt(),
              unsigned(sceKernelTotalFreeMemSize()/1024), unsigned(sceKernelMaxFreeMemSize()/1024));
    for (int i=0; i<10; ++i) {
        char name[96];
        snprintf(name,sizeof(name),"ms0:/PSP/GAME/POSTALQA/clip%d.bin",i);
        struct stat st;
        if (stat(name,&st)==0) continue;
        capture = sceIoOpen(name,PSP_O_WRONLY|PSP_O_CREAT|PSP_O_EXCL,0777);
        postalLog("capture %s fd=%d",name,capture);
        break;
    }
}
void drain() {
    if (!pending) return;
    SceInt64 wrote = 0;
    int rc = sceIoWaitAsync(capture,&wrote);
    pending = false;
    if (rc<0 || wrote!=sizeof(packet)) {
        postalLog("capture failed status=%d bytes=%d",rc,int(wrote));
        sceIoClose(capture);
        capture = -1;
    } else ++framesWritten;
}
void streetEnd() {
    drain();
    if (capture>=0) {
        int rc = sceIoClose(capture);
        capture = -1;
        postalLog("capture closed %d records=%u",rc,framesWritten);
    }
}
void finishTest(const char *why) {
    if (!finished) {
        finished=true;
        streetEnd();
        postalLog("test %s play_ms=%u bullets=%d",why,playTime,fired);
    }
    rspSetQuitStatus(1);
}
void streetFrame(const uint8_t *src, const unsigned *palette, int w, int h,
                 unsigned video, unsigned game, PostalMode mode) {
    if (finished) return;
    unsigned t = clockMs();
    if (mode==PostalMode::Play) {
        if (lastPlay) playTime += t-lastPlay;
        lastPlay=t;
    } else lastPlay=0;
    if (video==1 || t-lastLog>=10000) {
        postalLog("frames=%u game=%u stage=%u play_ms=%u pos=%d,%d hp=%d shots=%d",
                  video,game,phase,playTime,playerX,playerZ,health,fired);
        lastLog=t;
    }
    if (capture>=0 && w==848 && h==480 &&
        (!lastFrame || t-lastFrame>=(mode==PostalMode::Play ? 125u : 900u))) {
        drain(); // Do not reuse the packet until the preceding write is complete.
        if (capture>=0) {
            lastFrame=t;
            packet.tag=0x31545350; // PST1
            packet.ms=t-epoch; packet.playMs=playTime;
            packet.video=video; packet.game=game; packet.stage=phase;
            packet.mode=unsigned(mode); packet.buttons=lastButtons;
            packet.lx=lastX; packet.ly=lastY; packet.level=levelNo;
            packet.x=playerX; packet.z=playerZ; packet.hp=health; packet.bullets=fired;
            memcpy(packet.rgba,palette,sizeof(packet.rgba));
            for (int y=0; y<240; ++y) {
                const uint8_t *row = src+(2*y+1)*w;
                for (int x=0; x<424; ++x) packet.image[y][x]=row[2*x+1];
            }
            int rc=sceIoWriteAsync(capture,&packet,sizeof(packet));
            if (rc<0) {
                postalLog("capture submit failed %d",rc);
                sceIoClose(capture);
                capture=-1;
            } else pending=true;
        }
    }
    if (playTime>=122000) finishTest("done");
}
void streetInput(unsigned &buttons,int &x,int &y,PostalMode mode) {
    unsigned t=clockMs();
    if (finished || (buttons & PSP_CTRL_START) || t-epoch>=300000) {
        finishTest(finished ? "done" : (buttons & PSP_CTRL_START) ? "cancel" : "timeout");
        buttons=0; x=y=0;
        return;
    }
    x=y=0; buttons=0;
    if (mode==PostalMode::Play) {
        // A repeating input check only. No AI, path-finding or campaign progress.
        const unsigned aim[]={PSP_CTRL_SQUARE,PSP_CTRL_TRIANGLE,PSP_CTRL_CIRCLE,PSP_CTRL_CROSS};
        const int walk[][2]={{88,-65},{-88,65},{-65,-88},{65,88}};
        unsigned step=(playTime/1800)%4;
        if (playTime%1800<1400) buttons=aim[step];
        if (playTime%1800<950) { x=walk[step][0]; y=walk[step][1]; }
        if (playTime%15000>=13000 && playTime%15000<13700) buttons=PSP_CTRL_LTRIGGER;
    } else if (mode==PostalMode::Dead) {
        if (t%1500<220) buttons=PSP_CTRL_CROSS;
    } else if (phase==1) {
        unsigned dt=t-since;
        if (dt>=650 && dt<800) buttons=optionsSeen ? PSP_CTRL_UP : PSP_CTRL_DOWN;
        if (dt>=1450 && dt<1650) buttons=PSP_CTRL_CROSS;
    } else if (phase==7) {
        if (t-since>=1250) buttons=PSP_CTRL_CIRCLE;
    } else if (phase>=2 && phase<=5) {
        unsigned dt=t-since;
        if (dt>=1000 && (dt-1000)%1800<180) buttons=PSP_CTRL_CROSS;
    }
    lastButtons=buttons; lastX=x; lastY=y;
}
}
void streetStage(unsigned stage) {
    if (phase==stage || finished) return;
    phase=stage;
    if (stage==7) optionsSeen=true;
    since=clockMs();
    postalLog("stage=%u ms=%u",phase,since-epoch);
}
void streetPlayer(int level,int x,int z,int hp,int bullets) {
    streetStage(6);
    levelNo=level; playerX=x; playerZ=z; health=hp; fired=bullets;
}
