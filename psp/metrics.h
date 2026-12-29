// SPDX-License-Identifier: GPL-2.0-only
#pragma once
// Included only in the optional --trace-play build of play.cpp.
// Copies a bounded snapshot for external QA. The game never reads it.
#include "PowerUp.h"
static volatile int32_t playMetrics[14+64*3];
static volatile int32_t playItems[1+32*3];
static volatile int32_t playerDucking;
static void samplePlay(CRealm *realm, CDude *player, int level) {
    volatile int32_t *out = playMetrics;
    const int32_t clock = realm->m_time.GetGameTime();
    out[0] = -1;
    out[1] = level;
    out[2] = clock;
    out[3] = int(player->GetX());
    out[4] = int(player->GetZ());
    out[5] = int(player->m_dRot);
    out[6] = player->GetHealth();
    out[7] = player->GetCurrentWeapon();
    out[8] = player->IsDead();
    playerDucking = player->m_state == CThing3d::State_Duck;
    out[9] = realm->m_sHostileKills;
    out[10] = realm->m_sHostileBirths;
    out[11] = int(realm->m_dKillsPercentGoal);
    out[12] = realm->m_sPopulation;
    int n = 0;
    auto *tail = &realm->m_aclassTails[CThing::CPersonID];
    for (auto *it=realm->m_aclassHeads[CThing::CPersonID].m_pnNext;
         it && it!=tail && n<64; it=it->m_pnNext) {
        CPerson *person = (CPerson *)it->m_powner;
        if (!person || !(person->m_smash.m_bits & CSmash::Bad) ||
            person->m_stockpile.m_sHitPoints<=0) continue;
        out[14+n*3] = int(person->GetX());
        out[15+n*3] = int(person->GetZ());
        out[16+n*3] = person->m_stockpile.m_sHitPoints;
        ++n;
    }
    out[13] = n;
    n = 0;
    tail = &realm->m_aclassTails[CThing::CPowerUpID];
    for (auto *it=realm->m_aclassHeads[CThing::CPowerUpID].m_pnNext;
         it && it!=tail && n<32; it=it->m_pnNext) {
        CPowerUp *item = (CPowerUp *)it->m_powner;
        if (!item || item->m_stockpile.m_sHitPoints<=0) continue;
        playItems[1+n*3] = int(item->GetX());
        playItems[2+n*3] = int(item->GetZ());
        playItems[3+n*3] = item->m_stockpile.m_sHitPoints;
        ++n;
    }
    playItems[0] = n;
    out[0] = clock;
}
