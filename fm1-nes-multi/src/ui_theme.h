/* SPDX-License-Identifier: MPL-2.0 */
/* 4 Selectable Themes (Famicom / GameBoy / Neon / Cream) + 3 Languages (ZH / EN / JA) + GLO Settings */
#pragma once
#include <stdint.h>

enum {
    THEME_FAMICOM = 0,
    THEME_GAMEBOY = 1,
    THEME_NEON    = 2,
    THEME_CREAM   = 3,
    THEME_COUNT   = 4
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
    uint16_t hi1;       /* lead / red */
    uint16_t hi2;       /* harm / gold */
    uint16_t hi3;       /* bass / sky */
    uint16_t hi4;       /* drum / mint */
    uint16_t key_w;
    uint16_t key_b;
} fm1_theme_t;

static const fm1_theme_t FM1_THEMES[THEME_COUNT] = {
    /* 0: FAMICOM (Classic Red + Metallic Gold + Warm Ivory + Deep CRT) */
    {
        .bg = 0x18A3, .card = 0x2904, .card2 = 0x3945, .header = 0xB0E5,
        .accent = 0xE588, .accent_dk = 0x8B24, .sel_bg = 0xE1C8, .sel_txt = 0x18A3,
        .text = 0xF77A, .muted = 0x8BD0, .hi1 = 0xE1C8, .hi2 = 0xE588,
        .hi3 = 0x5E5F, .hi4 = 0x4EF3, .key_w = 0xF77A, .key_b = 0x3945
    },
    /* 1: GAME BOY (Retro DMG Olive-Green LCD) */
    {
        .bg = 0x09C2, .card = 0x1AC3, .card2 = 0x2BE4, .header = 0x34A6,
        .accent = 0x9EE9, .accent_dk = 0x4D66, .sel_bg = 0x9EE9, .sel_txt = 0x09C2,
        .text = 0xDFEC, .muted = 0x6DE7, .hi1 = 0xDFEC, .hi2 = 0x9EE9,
        .hi3 = 0x7E48, .hi4 = 0xB74A, .key_w = 0xDFEC, .key_b = 0x1AC3
    },
    /* 2: NEON CYBER (Deep Indigo + Hot Pink + Electric Cyan) */
    {
        .bg = 0x1045, .card = 0x2088, .card2 = 0x30EC, .header = 0x9094,
        .accent = 0xF977, .accent_dk = 0x6132, .sel_bg = 0x07FF, .sel_txt = 0x1045,
        .text = 0xF7DF, .muted = 0x8C57, .hi1 = 0xF977, .hi2 = 0xFFE6,
        .hi3 = 0x07FF, .hi4 = 0x47F4, .key_w = 0xF7DF, .key_b = 0x30EC
    },
    /* 3: CREAM KAWAII (Warm Pastel Milk-Tea + Coral Pink + Mint) */
    {
        .bg = 0xFF7C, .card = 0xFFFF, .card2 = 0xFEF8, .header = 0xFB4E,
        .accent = 0x2968, .accent_dk = 0xBDF7, .sel_bg = 0xFB4E, .sel_txt = 0xFFFF,
        .text = 0x2968, .muted = 0x73B1, .hi1 = 0xFB4E, .hi2 = 0xFDE6,
        .hi3 = 0x563F, .hi4 = 0x1633, .key_w = 0xFFFF, .key_b = 0x39E9
    }
};

/* Global User Settings (editable via GLO button) */
typedef struct {
    uint8_t theme;       /* 0..3 */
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
    STR_MUTED, STR_BACK_GAME, STR_REC_LOOP, STR_MENU,
    STR_FX_PAGE, STR_SYNTH_PAGE,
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
    [STR_BACK_GAME]  = { "回遊戲",      "GAME",           "ゲームへ" },
    [STR_REC_LOOP]   = { "錄循環",      "LOOP",           "録音" },
    [STR_MENU]       = { "選單",        "MENU",           "メニュー" },
    [STR_FX_PAGE]    = { "效果器",      "FX PAGE",        "エフェクト" },
    [STR_SYNTH_PAGE] = { "音色塑形",    "SYNTH",          "シンセ調整" },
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
    { "紅白機", "FAMICOM", "ファミコン" },
    { "掌機綠", "GAMEBOY", "ゲームボーイ" },
    { "霓虹紫", "NEON",    "ネオン" },
    { "奶油粉", "CREAM",   "クリーム" },
};

static const char *const LANG_NAMES[LANG_COUNT] = {
    "繁體中文", "ENGLISH", "日本語"
};

static inline const char *ui_s(uint32_t id)
{
    return UI_STR[id % STR_COUNT][g_cfg.lang % LANG_COUNT];
}
