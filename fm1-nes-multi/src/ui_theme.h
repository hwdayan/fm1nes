/* SPDX-License-Identifier: MPL-2.0 */
/* 5 Iconic Nintendo Themes (Famicom / Mario / Kirby / Zelda / SNES Cream)
 * + 3 Languages (ZH / EN / JA) + GLO Global Settings for FM-1 NES Multi v3.0 */
#pragma once
#include <stdint.h>

enum {
    THEME_FAMICOM = 0,
    THEME_MARIO   = 1,
    THEME_KIRBY   = 2,
    THEME_ZELDA   = 3,
    THEME_SNES    = 4,
    THEME_COUNT   = 5
};

enum {
    LANG_ZH    = 0,
    LANG_EN    = 1,
    LANG_JA    = 2,
    LANG_COUNT = 3
};

typedef struct {
    uint16_t bg;
    uint16_t card;
    uint16_t card2;
    uint16_t header;
    uint16_t accent;    /* primary border/gold */
    uint16_t accent_dk; /* subtle border */
    uint16_t sel_bg;
    uint16_t sel_txt;
    uint16_t text;
    uint16_t muted;
    uint16_t hi1;       /* lead */
    uint16_t hi2;       /* harm */
    uint16_t hi3;       /* bass */
    uint16_t hi4;       /* drum */
    uint16_t key_w;
    uint16_t key_b;
} fm1_theme_t;

static const fm1_theme_t FM1_THEMES[THEME_COUNT] = {
    /* 0: 紅白機 FAMICOM (Classic Crimson + Metallic Gold + Deep CRT) */
    {
        .bg = 0x18A3, .card = 0x2904, .card2 = 0x3986, .header = 0xB0E5,
        .accent = 0xED87, .accent_dk = 0x8304, .sel_bg = 0xFAEE, .sel_txt = 0x18A3,
        .text = 0xFFBB, .muted = 0xA4B3, .hi1 = 0xFAEE, .hi2 = 0xF628,
        .hi3 = 0x5E3F, .hi4 = 0x4F53, .key_w = 0xFFBB, .key_b = 0x3986
    },
    /* 1: 瑪利歐 MARIO (Midnight Starry Blue + Red Cap + Coin Gold + Pipe Green) */
    {
        .bg = 0x1108, .card = 0x198C, .card2 = 0x2230, .header = 0xD924,
        .accent = 0xFEA5, .accent_dk = 0x4B55, .sel_bg = 0xFEA5, .sel_txt = 0x1108,
        .text = 0xFFFF, .muted = 0x9DBD, .hi1 = 0xFA69, .hi2 = 0xFEA5,
        .hi3 = 0x563F, .hi4 = 0x3F0D, .key_w = 0xFFFF, .key_b = 0x2230
    },
    /* 2: 星之卡比 KIRBY (Dreamy Starry Indigo + Berry Pink + Star Gold) */
    {
        .bg = 0x18A6, .card = 0x2909, .card2 = 0x398D, .header = 0xE271,
        .accent = 0xFEC9, .accent_dk = 0x6AB3, .sel_bg = 0xFB95, .sel_txt = 0x18A6,
        .text = 0xFFBF, .muted = 0xBD5B, .hi1 = 0xFB95, .hi2 = 0xFEC9,
        .hi3 = 0x6EDF, .hi4 = 0x6F96, .key_w = 0xFFBF, .key_b = 0x398D
    },
    /* 3: 薩爾達 ZELDA (Hyrule Deep Forest Emerald + Triforce Gold + Master Sword Cyan) */
    {
        .bg = 0x0902, .card = 0x11A4, .card2 = 0x2246, .header = 0x1B68,
        .accent = 0xF647, .accent_dk = 0x438B, .sel_bg = 0xF647, .sel_txt = 0x0902,
        .text = 0xF7FD, .muted = 0x8DD4, .hi1 = 0xFBAC, .hi2 = 0xF647,
        .hi3 = 0x5F1F, .hi4 = 0x6F93, .key_w = 0xF7FD, .key_b = 0x2246
    },
    /* 4: 超任奶茶 SNES CREAM (High-Contrast Warm Milk-Tea Caramel + Espresso Ink + SNES 4-Color) */
    {
        .bg = 0xE697, .card = 0xF75B, .card2 = 0xEEB8, .header = 0xB9A9,
        .accent = 0xB242, .accent_dk = 0x9BEC, .sel_bg = 0xB9A9, .sel_txt = 0xFFDE,
        .text = 0x20C2, .muted = 0x6AA8, .hi1 = 0xC148, .hi2 = 0xB2E1,
        .hi3 = 0x1AF4, .hi4 = 0x13C9, .key_w = 0xFFDE, .key_b = 0x6AA8
    }
};

/* Global User Settings (editable via GLO button) */
typedef struct {
    uint8_t theme;       /* 0..4 (Famicom / Mario / Kirby / Zelda / SNES) */
    uint8_t lang;        /* 0=ZH, 1=EN, 2=JA */
    uint8_t sfx_led;     /* 0=OFF, 1=DIM */
    uint8_t player_led;  /* 0=OFF (default: pure original-song guide!), 1=ON */
    uint8_t jam_vol;     /* 50..150% synth lead loudness vs BGM (default 110%) */
} fm1_global_cfg_t;

static fm1_global_cfg_t g_cfg = {
    .theme = THEME_FAMICOM,
    .lang = LANG_ZH,
    .sfx_led = 1,
    .player_led = 0,
    .jam_vol = 110
};

static inline const fm1_theme_t *ui_th(void)
{
    return &FM1_THEMES[g_cfg.theme % THEME_COUNT];
}

/* Trilingual UI Strings [LANG_COUNT] */
enum {
    STR_TITLE = 0, STR_CART, STR_EMPTY, STR_DEMO,
    STR_JAM_TITLE, STR_LOOP_ON, STR_PAUSED,
    STR_TEMPO, STR_VOICE, STR_TARGET,
    STR_CH_LEAD, STR_CH_HARM, STR_CH_BASS, STR_CH_DRUM,
    STR_MUTED, STR_BOT_PAUSE, STR_BOT_GAME, STR_BOT_RESUME, STR_REC_LOOP, STR_MENU,
    STR_P0_TAG, STR_P1_TAG,
    STR_GLO_TITLE, STR_GLO_THEME, STR_GLO_LANG, STR_GLO_SFX, STR_GLO_PLED, STR_GLO_JVOL,
    STR_ON, STR_OFF, STR_DIM, STR_BACK,
    STR_COUNT
};

static const char *const UI_STR[STR_COUNT][LANG_COUNT] = {
    [STR_TITLE]      = { "紅白機多遊戲", "FM-1 NES MULTI", "ファミコン" },
    [STR_CART]       = { "卡帶",        "CART",           "ゲーム" },
    [STR_EMPTY]      = { "空卡帶",      "EMPTY",          "内蔵デモ" },
    [STR_DEMO]       = { "內建示範",    "BUILT-IN DEMO",  "内蔵デモ" },
    [STR_JAM_TITLE]  = { "紅白機演奏",  "FAMICOM JAM",    "ファミコン演奏" },
    [STR_LOOP_ON]    = { "循環中",      "LOOP ON",        "ループ中" },
    [STR_PAUSED]     = { "暫停中",      "PAUSED",         "一時停止" },
    [STR_TEMPO]      = { "調速",        "TEMPO",          "テンポ" },
    [STR_VOICE]      = { "音色",        "VOICE",          "音色" },
    [STR_TARGET]     = { "目標",        "TARGET",         "対象" },
    [STR_CH_LEAD]    = { "主旋律",      "LEAD",           "主旋律" },
    [STR_CH_HARM]    = { "和聲",        "HARM",           "ハモリ" },
    [STR_CH_BASS]    = { "低音",        "BASS",           "ベース" },
    [STR_CH_DRUM]    = { "鼓組",        "DRUM",           "ドラム" },
    [STR_MUTED]      = { "靜音",        "MUTED",          "消音" },
    [STR_BOT_PAUSE]  = { "PLAY暫停",    "PLAY:STOP",      "PLAY停止" },
    [STR_BOT_GAME]   = { "PLAY回遊",    "PLAY:GAME",      "PLAY復帰" },
    [STR_BOT_RESUME] = { "SEL繼續",     "SEL:PLAY",       "SEL再開" },
    [STR_REC_LOOP]   = { "REC錄/清",    "REC:LOOP",       "REC録音" },
    [STR_MENU]       = { "選單",        "MENU",           "メニュー" },
    [STR_P0_TAG]     = { "P1音色",      "P1 WAVE",        "P1音色" },
    [STR_P1_TAG]     = { "P2塑形",      "P2 EDIT",        "P2調整" },
    [STR_GLO_TITLE]  = { "系統設定",    "GLOBAL SETUP",   "システム設定" },
    [STR_GLO_THEME]  = { "面板配色",    "THEME",          "テーマ" },
    [STR_GLO_LANG]   = { "顯示語言",    "LANGUAGE",       "言語" },
    [STR_GLO_SFX]    = { "效果音燈",    "SFX LED",        "効果音灯" },
    [STR_GLO_PLED]   = { "玩家鍵燈",    "KEY LED",        "鍵盤灯" },
    [STR_GLO_JVOL]   = { "主奏比例",    "JAM MIX",        "バランス" },
    [STR_ON]         = { "開啟",        "ON",             "オン" },
    [STR_OFF]        = { "關閉",        "OFF",            "オフ" },
    [STR_DIM]        = { "微光",        "DIM",            "弱光" },
    [STR_BACK]       = { "返回",        "BACK",           "戻る" },
};

static const char *const THEME_NAMES[THEME_COUNT][LANG_COUNT] = {
    { "紅白機",   "FAMICOM", "ファミコン" },
    { "瑪利歐",   "MARIO",   "マリオ" },
    { "星之卡比", "KIRBY",   "カービィ" },
    { "薩爾達",   "ZELDA",   "ゼルダ" },
    { "超任奶茶", "SNES",    "スーファミ" },
};

static const char *const LANG_NAMES[LANG_COUNT] = {
    "繁體中文", "ENGLISH", "日本語"
};

static inline const char *ui_s(uint32_t id)
{
    return UI_STR[id % STR_COUNT][g_cfg.lang % LANG_COUNT];
}
