// SPDX-License-Identifier: GPL-2.0-only
#pragma once
#include <stdint.h>

void postalLog(const char *fmt, ...) __attribute__((format(printf,1,2)));
uint8_t *postalVideoInit(int width, int height);
void postalPresent(const void *palette);
void postalPoll();
void postalVideoStop();
void postalMemory(const char *stage);
bool postalLowMemory();
bool postalReplace(const char *temporary, const char *destination);
void postalRecover(const char *destination);
#ifdef POSTAL_STREET_TEST
void streetStage(unsigned stage);
void streetPlayer(int level, int x, int z, int health, int bullets);
#endif

enum class PostalMode { Menu, Play, Dead };
void postalSetMode(PostalMode mode);
PostalMode postalGetMode();
void postalMove(double *speed, double *angle);
bool postalAim(double *angle);
int postalDialog(const char *title, const char *message,
                 const char *accept, const char *cancel = nullptr,
                 const char *alternate = nullptr);
