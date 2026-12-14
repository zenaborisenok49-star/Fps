"""
Neon Token Clicker HD — Arcade/OpenGL version (Arcade 3.x)
Требуется: pip install arcade pygame
"""
import arcade
import pygame
import math
import random
import json
import os
import sys
import array
import time

# --- ЗВУК: используем только pygame.mixer (без создания окна pygame) ---
try:
    pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
    SND_OK = True
except Exception:
    SND_OK = False

# --- ЦВЕТА ---
BG_DARK     = (12, 14, 20)
CARD_BG     = (24, 28, 40)
CARD_BORDER = (60, 70, 90)
TXT_MAIN    = (240, 240, 255)
TXT_SUB     = (150, 160, 180)
NEON_CYAN   = (0, 255, 255)
NEON_PINK   = (255, 0, 128)
NEON_GOLD   = (255, 200, 50)
NEON_PURPLE = (180, 50, 255)
BTN_BUY     = (40, 200, 120)
BTN_DISABLED= (50, 55, 70)
BTN_ACTIVE  = (80, 120, 200)

# --- ПУТЬ К ФАЙЛУ СОХРАНЕНИЯ ---
if getattr(sys, 'frozen', False):
    SAVE_FILE = os.path.join(os.path.dirname(sys.executable), "save.json")
else:
    SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save.json")


# --- КЭШ ТЕКСТА (Arcade.Text хранит текстуру и переиспользует её) ---
class TextCache:
    def __init__(self, max_size=2000):
        self.cache = {}
        self.max_size = max_size

    def get(self, text, size, color, bold=True, anchor_x="center", anchor_y="center"):
        key = (str(text), int(size), tuple(color), bold, anchor_x, anchor_y)
        if key not in self.cache:
            if len(self.cache) >= self.max_size:
                for k in list(self.cache.keys())[:self.max_size // 2]:
                    del self.cache[k]
            try:
                t = arcade.Text(
                    str(text), 0, 0, color,
                    font_size=int(size),
                    anchor_x=anchor_x, anchor_y=anchor_y,
                    bold=bold,
                    font_name=("Segoe UI", "Arial", "DejaVu Sans"),
                )
            except Exception:
                t = arcade.Text(
                    str(text), 0, 0, color,
                    font_size=int(size),
                    anchor_x=anchor_x, anchor_y=anchor_y,
                    bold=bold,
                )
            self.cache[key] = t
        return self.cache[key]

    def draw(self, text, x, y, size, color, bold=True,
             anchor_x="center", anchor_y="center"):
        t = self.get(text, size, color, bold, anchor_x, anchor_y)
        t.x = x
        t.y = y
        t.draw()


TEXTCACHE = TextCache()


def fmt(n):
    return f"{int(n):,}".replace(",", " ")


# --- ЗВУКИ (процедурная генерация буферов) ---
_CLICK_CACHE = {}

def make_click_sound(pitch=1.0):
    if not SND_OK:
        return None
    key = round(pitch, 2)
    if key in _CLICK_CACHE:
        return _CLICK_CACHE[key]
    n = int(44100 * 0.05)
    freq = 880 * pitch
    buf = array.array("h")
    for i in range(n):
        t = i / 44100
        val = math.sin(2 * math.pi * freq * t) * math.exp(-t * 40)
        val += random.uniform(-0.2, 0.2) * math.exp(-t * 80)
        buf.append(int(max(-1, min(1, val)) * 12000))
    snd = pygame.mixer.Sound(buffer=buf)
    _CLICK_CACHE[key] = snd
    return snd


def make_buy_sound():
    if not SND_OK:
        return None
    n = int(44100 * 0.15)
    buf = array.array("h")
    for i in range(n):
        t = i / 44100
        val = math.sin(2 * math.pi * 440 * t) * math.exp(-t * 15)
        val += math.sin(2 * math.pi * 660 * t) * math.exp(-t * 15)
        buf.append(int(max(-1, min(1, val * 0.5)) * 15000))
    return pygame.mixer.Sound(buffer=buf)


def make_prestige_sound():
    if not SND_OK:
        return None
    n = int(44100 * 0.6)
    buf = array.array("h")
    for i in range(n):
        t = i / 44100
        freq = 440 + (t * 880)
        val = math.sin(2 * math.pi * freq * t) * math.exp(-t * 4)
        buf.append(int(max(-1, min(1, val)) * 15000))
    return pygame.mixer.Sound(buffer=buf)


snd_click_base = make_click_sound(1.0)
snd_buy        = make_buy_sound()
snd_prestige   = make_prestige_sound()


# --- ЭФФЕКТЫ ---
class FloatingText:
    def __init__(self, x, y, text, color, size=24, speed=3.0):
        self.x, self.y = x, y
        self.text, self.color, self.size = text, color, size
        self.speed = speed
        self.life = 40.0

    def update(self, dt):
        self.y += self.speed * dt
        self.life -= dt

    def draw(self, sc=1.0):
        if self.life <= 0:
            return
        TEXTCACHE.draw(self.text, self.x, self.y, self.size * sc,
                       self.color, True, "center", "center")


class Particle:
    def __init__(self, x, y, color):
        self.x, self.y = x, y
        ang = random.uniform(0, math.pi * 2)
        spd = random.uniform(3, 8)
        self.vx = math.cos(ang) * spd
        self.vy = math.sin(ang) * spd
        self.color = color
        self.size = random.randint(2, 5)
        self.life, self.max_life = 20.0, 20.0

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vx *= 0.92
        self.vy *= 0.92
        self.life -= dt

    def draw(self):
        if self.life <= 0:
            return
        arcade.draw_circle_filled(self.x, self.y, self.size, self.color)


# --- ОКНО С ГАРАНТИРОВАННЫМ СОХРАНЕНИЕМ ПРИ ЗАКРЫТИИ ---
class GameWindow(arcade.Window):
    """Переопределяет on_close, чтобы перед выходом всегда сохранять игру."""
    def __init__(self, width, height, title, resizable=True):
        super().__init__(width, height, title, resizable=resizable)
        self._game_view = None

    def on_close(self):
        if self._game_view is not None:
            try:
                self._game_view.save_game()
            except Exception as e:
                print(f"Ошибка сохранения при закрытии: {e}")
        super().on_close()


# --- ОСНОВНОЕ ПРЕДСТАВЛЕНИЕ ---
class GameView(arcade.View):
    def __init__(self, window):
        super().__init__(window)

        # состояние
        self.state = "playing"
        self.score, self.clicks, self.pwr, self.cps = 0, 0, 1, 0
        self.p_cost, self.a_cost = 15, 50
        self.snd_on = True

        self.prestige_cores = 0
        self.prestige_mult = 1.0

        self.gfx_level = 2
        self.fps_limit = 60

        self.combo = 1.0
        self.combo_timer = 0.0
        self.last_click_time = 0.0

        self.golden_active = False
        self.golden_rect = pygame.Rect(0, 0, 0, 0)
        self.golden_timer = 0.0
        self.golden_next_timer = random.uniform(40.0, 80.0)

        self.buff_mult = 1
        self.buff_timer = 0.0

        self.floating_texts = []
        self.particles = []
        self.core_pulse = 0.0
        self.is_fullscreen = False

        self.vw = 1280
        self.vh = 720
        self.sc = 1.0
        self.zoom = 1.0
        self.camera = None

        self._mx_pygame = 0
        self._my_pygame = 0

        self.load_game()
        self.setup_ui()
        self.save_timer = time.monotonic()

    # --- ЖИЗНЕННЫЙ ЦИКЛ ---
    def on_show_view(self):
        arcade.set_background_color(BG_DARK)
        self.update_resolution()

    def on_close(self):
        """На случай, если кто-то вызовет view.on_close() напрямую."""
        self.save_game()

    def update_resolution(self):
        w, h = self.window.get_size()
        if h <= 720:
            self.vh = max(180, h)
            self.vw = max(200, w)
        else:
            self.vh = 720
            self.vw = int(720 * w / max(1, h))
        self.sc = self.vh / 720.0
        self.zoom = h / self.vh

        if self.camera is None:
            self.camera = arcade.Camera2D()
        self.camera.position = (self.vw / 2, self.vh / 2)
        self.camera.zoom = self.zoom
        self.setup_ui()

    def on_resize(self, width, height):
        self.update_resolution()

    # --- FPS LIMIT (Arcade 3.x) ---
    def set_fps_limit(self, fps):
        """fps = 30 / 60 / 120 / 0 (0 = MAX)."""
        self.fps_limit = fps
        try:
            if fps == 0:
                rate = 1.0 / 1000.0
                self.window.set_vsync(False)
            else:
                rate = 1.0 / float(fps)
                self.window.set_vsync(True)
            self.window.set_update_rate(rate)
            self.window.set_draw_rate(rate)
        except Exception as e:
            print(f"Не удалось выставить лимит FPS: {e}")

    # --- ВСПОМОГАТЕЛЬНЫЕ МЕТОДЫ ---
    def fs(self, base_size):
        return max(8, int(base_size * self.sc))

    def ty(self, y):
        return self.vh - y

    # --- СОХРАНЕНИЕ / ЗАГРУЗКА ---
    def save_game(self):
        data = {
            "score": int(self.score),
            "clicks": int(self.clicks),
            "pwr": self.pwr,
            "cps": self.cps,
            "p_cost": self.p_cost,
            "a_cost": self.a_cost,
            "prestige_cores": self.prestige_cores,
        }
        try:
            with open(SAVE_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"Ошибка сохранения: {e}")

    def load_game(self):
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.score = data.get("score", 0)
                self.clicks = data.get("clicks", 0)
                self.pwr = data.get("pwr", 1)
                self.cps = data.get("cps", 0)
                self.p_cost = data.get("p_cost", 15)
                self.a_cost = data.get("a_cost", 50)
                self.prestige_cores = data.get("prestige_cores", 0)
                self.prestige_mult = 1.0 + self.prestige_cores
        except FileNotFoundError:
            pass
        except Exception as e:
            print(f"Ошибка загрузки: {e}")

    def reset_progress(self):
        self.score, self.clicks, self.pwr, self.cps = 0, 0, 1, 0
        self.p_cost, self.a_cost = 15, 50
        self.prestige_cores = 0
        self.prestige_mult = 1.0
        self.save_game()

    # --- ПРЕСТИЖ ---
    def get_prestige_cost(self):
        return int(10000 * ((self.prestige_cores + 1) ** 2))

    def do_prestige(self):
        cost = self.get_prestige_cost()
        if self.score >= cost:
            self.prestige_cores += 1
            self.prestige_mult = 1.0 + self.prestige_cores
            self.score = 0
            self.clicks = 0
            self.pwr = 1
            self.cps = 0
            self.p_cost = 15
            self.a_cost = 50
            self.combo = 1.0
            self.combo_timer = 0.0
            self.buff_mult = 1
            self.buff_timer = 0.0
            self.golden_active = False
            self.golden_next_timer = random.uniform(40.0, 80.0)
            self.particles.clear()
            self.floating_texts.clear()
            if self.snd_on and snd_prestige:
                snd_prestige.play()
            self.floating_texts.append(FloatingText(
                self.vw // 2, self.vh // 2,
                f"PRESTIGE! x{self.prestige_mult:.0f} MULT",
                NEON_PURPLE, 42, speed=1.5
            ))
            self.save_game()

    # --- UI LAYOUT ---
    def setup_ui(self):
        sc = self.sc
        cx = self.vw // 2

        self.r_fps  = pygame.Rect(int(15*sc),  int(15*sc), int(80*sc),  int(30*sc))
        self.r_snd  = pygame.Rect(int(105*sc), int(15*sc), int(130*sc), int(30*sc))
        self.r_fs   = pygame.Rect(self.vw - int(225*sc), int(15*sc), int(170*sc), int(30*sc))
        self.r_gear = pygame.Rect(self.vw - int(45*sc),  int(15*sc), int(30*sc),  int(30*sc))

        bs = int(220 * sc)
        self.core_center = (cx, int(330 * sc))
        self.core_radius = bs // 2
        self.r_core = pygame.Rect(0, 0, bs, bs)
        self.r_core.center = self.core_center

        pw, ph = int(520*sc), int(140*sc)
        px, py = (self.vw - pw)//2, self.vh - ph - int(25*sc)
        self.r_panel = pygame.Rect(px, py, pw, ph)

        bw, bh = (pw - int(50*sc))//2, int(55*sc)
        by = py + ph - bh - int(20*sc)
        self.b_pwr = pygame.Rect(px + int(20*sc), by, bw, bh)
        self.b_aut = pygame.Rect(px + pw - bw - int(20*sc), by, bw, bh)

        self.b_prestige = pygame.Rect(
            (self.vw - int(320*sc))//2, int(445*sc), int(320*sc), int(45*sc))

        bg_w = min(self.vw - int(40*sc), int(880*sc))
        bg_h = int(520*sc)
        bg_x = (self.vw - bg_w) // 2
        bg_y = (self.vh - bg_h) // 2
        self.r_settings_bg = pygame.Rect(bg_x, bg_y, bg_w, bg_h)

        fw, fh, fgap = int(100*sc), int(45*sc), int(20*sc)
        f_total = fw * 4 + fgap * 3
        fx = cx - f_total // 2
        fy = bg_y + int(120*sc)
        self.b_fps_30  = pygame.Rect(fx, fy, fw, fh)
        self.b_fps_60  = pygame.Rect(fx + (fw + fgap), fy, fw, fh)
        self.b_fps_120 = pygame.Rect(fx + (fw + fgap)*2, fy, fw, fh)
        self.b_fps_inf = pygame.Rect(fx + (fw + fgap)*3, fy, fw, fh)

        gw, gh, ggap = int(130*sc), int(45*sc), int(20*sc)
        g_total = gw * 3 + ggap * 2
        gx = cx - g_total // 2
        gy = bg_y + int(240*sc)
        self.b_gfx_low  = pygame.Rect(gx, gy, gw, gh)
        self.b_gfx_med  = pygame.Rect(gx + (gw + ggap), gy, gw, gh)
        self.b_gfx_high = pygame.Rect(gx + (gw + ggap)*2, gy, gw, gh)

        rw, cw, b_gap = int(200*sc), int(150*sc), int(30*sc)
        total_bw = rw + cw + b_gap
        bx = cx - total_bw // 2
        by_btn = bg_y + bg_h - int(90*sc)
        self.b_reset = pygame.Rect(bx, by_btn, rw, fh)
        self.b_close = pygame.Rect(bx + rw + b_gap, by_btn, cw, fh)

    # --- МЫШЬ ---
    def screen_to_pygame(self, sx, sy):
        w, h = self.window.get_size()
        wx = (sx - w / 2) / self.zoom + self.vw / 2
        wy = (sy - h / 2) / self.zoom + self.vh / 2
        return wx, self.vh - wy

    def on_mouse_motion(self, x, y, dx, dy):
        self._mx_pygame, self._my_pygame = self.screen_to_pygame(x, y)

    def on_mouse_press(self, x, y, button, modifiers):
        if button == arcade.MOUSE_BUTTON_LEFT:
            mx, my = self.screen_to_pygame(x, y)
            self.handle_click(mx, my)

    # --- ОБРАБОТКА КЛИКОВ ---
    def handle_click(self, mx, my):
        if self.state == "settings":
            if   self.b_fps_30.collidepoint(mx, my):  self.set_fps_limit(30)
            elif self.b_fps_60.collidepoint(mx, my):  self.set_fps_limit(60)
            elif self.b_fps_120.collidepoint(mx, my): self.set_fps_limit(120)
            elif self.b_fps_inf.collidepoint(mx, my): self.set_fps_limit(0)
            elif self.b_gfx_low.collidepoint(mx, my):  self.gfx_level = 0
            elif self.b_gfx_med.collidepoint(mx, my):  self.gfx_level = 1
            elif self.b_gfx_high.collidepoint(mx, my): self.gfx_level = 2
            elif self.b_reset.collidepoint(mx, my):
                self.reset_progress()
                self.state = "playing"
                self.floating_texts.append(FloatingText(
                    self.vw // 2, self.vh // 2, "PROGRESS RESET", NEON_PINK, 36))
                if self.snd_on and snd_buy:
                    snd_buy.play()
            elif self.b_close.collidepoint(mx, my):
                self.state = "playing"
            return

        if self.r_gear.collidepoint(mx, my):
            self.state = "settings"
            return

        if self.b_prestige.collidepoint(mx, my):
            self.do_prestige()
            return

        # Золотой бонус
        if self.golden_active and self.golden_rect.collidepoint(mx, my):
            self.golden_active = False
            self.golden_next_timer = random.uniform(40.0, 80.0)
            self.buff_mult = 7
            self.buff_timer = 10.0
            self.floating_texts.append(FloatingText(
                mx, self.ty(my), "x7 BONUS!", NEON_GOLD, 36))
            if self.gfx_level > 0 and len(self.particles) < 40:
                for _ in range(20):
                    self.particles.append(Particle(mx, self.ty(my), NEON_GOLD))
            if self.snd_on and snd_buy:
                snd_buy.play()
            return

        # Клик по ядру
        if self.r_core.collidepoint(mx, my):
            now = time.monotonic()
            if now - self.last_click_time < 0.6:
                self.combo = min(self.combo + 0.05, 5.0)
            else:
                self.combo = 1.0
            self.combo_timer = 1.2
            self.last_click_time = now

            self.core_pulse = 1.0
            dmg = int(self.pwr * self.combo * self.buff_mult * self.prestige_mult)
            self.score += dmg
            self.clicks += 1

            if self.gfx_level > 0 and len(self.particles) < (20 if self.gfx_level == 1 else 40):
                for _ in range(6):
                    self.particles.append(Particle(
                        mx, self.ty(my),
                        NEON_PURPLE if self.prestige_cores > 0 else NEON_CYAN))

            self.floating_texts.append(FloatingText(
                mx, self.ty(my), f"+{fmt(dmg)}",
                NEON_PURPLE if self.prestige_cores > 0 else NEON_CYAN, 28))

            if self.snd_on and snd_click_base:
                pitch = min(2.0, 0.8 + (self.combo * 0.2))
                make_click_sound(pitch).play()

        elif self.b_pwr.collidepoint(mx, my) and self.score >= self.p_cost:
            self.score -= self.p_cost
            self.pwr += 1
            self.p_cost = int(self.p_cost * 1.35)
            if self.snd_on and snd_buy:
                snd_buy.play()

        elif self.b_aut.collidepoint(mx, my) and self.score >= self.a_cost:
            self.score -= self.a_cost
            self.cps += 1
            self.a_cost = int(self.a_cost * 1.4)
            if self.snd_on and snd_buy:
                snd_buy.play()

        elif self.r_snd.collidepoint(mx, my):
            self.snd_on = not self.snd_on

        elif self.r_fs.collidepoint(mx, my):
            self.toggle_fullscreen()

    def toggle_fullscreen(self):
        self.is_fullscreen = not self.is_fullscreen
        self.window.set_fullscreen(self.is_fullscreen)

    # --- ХЕЛПЕРЫ РИСОВАНИЯ (скруглённые прямоугольники) ---
    def draw_rect_f(self, rect, color, radius=0):
        r = int(min(radius, rect.width // 2, rect.height // 2)) if radius else 0
        if r <= 0:
            arcade.draw_lrbt_rectangle_filled(
                rect.left, rect.right,
                self.ty(rect.bottom), self.ty(rect.top), color
            )
            return

        # центральная горизонтальная полоса
        arcade.draw_lrbt_rectangle_filled(
            rect.left, rect.right,
            self.ty(rect.bottom) + r, self.ty(rect.top) - r, color
        )
        # четыре угловых круга
        arcade.draw_circle_filled(rect.left + r,  self.ty(rect.bottom) + r,
                                  r, color, num_segments=24)
        arcade.draw_circle_filled(rect.right - r, self.ty(rect.bottom) + r,
                                  r, color, num_segments=24)
        arcade.draw_circle_filled(rect.left + r,  self.ty(rect.top) - r,
                                  r, color, num_segments=24)
        arcade.draw_circle_filled(rect.right - r, self.ty(rect.top) - r,
                                  r, color, num_segments=24)

    def draw_rect_o(self, rect, color, width=2, radius=0):
        r = int(min(radius, rect.width // 2, rect.height // 2)) if radius else 0
        if r <= 0:
            arcade.draw_lrbt_rectangle_outline(
                rect.left, rect.right,
                self.ty(rect.bottom), self.ty(rect.top), color, border_width=width
            )
            return

        # 4 стороны (без углов)
        arcade.draw_line(rect.left + r, self.ty(rect.bottom),
                         rect.right - r, self.ty(rect.bottom), color, width)
        arcade.draw_line(rect.left + r, self.ty(rect.top),
                         rect.right - r, self.ty(rect.top), color, width)
        arcade.draw_line(rect.left, self.ty(rect.bottom) + r,
                         rect.left, self.ty(rect.top) - r, color, width)
        arcade.draw_line(rect.right, self.ty(rect.bottom) + r,
                         rect.right, self.ty(rect.top) - r, color, width)

        # 4 угловые дуги
        arcade.draw_circle_outline(rect.left + r,  self.ty(rect.bottom) + r,
                                   r, color, border_width=width, num_segments=24)
        arcade.draw_circle_outline(rect.right - r, self.ty(rect.bottom) + r,
                                   r, color, border_width=width, num_segments=24)
        arcade.draw_circle_outline(rect.left + r,  self.ty(rect.top) - r,
                                   r, color, border_width=width, num_segments=24)
        arcade.draw_circle_outline(rect.right - r, self.ty(rect.top) - r,
                                   r, color, border_width=width, num_segments=24)

    def draw_text_center(self, text, cx, cy, size, color, bold=True):
        TEXTCACHE.draw(text, cx, self.ty(cy), size, color, bold, "center", "center")

    def draw_text_tl(self, text, left, top, size, color, bold=True):
        TEXTCACHE.draw(text, left, self.ty(top), size, color, bold, "left", "top")

    def draw_circle(self, cx, cy, r, color):
        arcade.draw_circle_filled(cx, self.ty(cy), r, color, num_segments=64)

    def draw_circle_outline(self, cx, cy, r, color, width=2):
        arcade.draw_circle_outline(cx, self.ty(cy), r, color,
                                   border_width=width, num_segments=64)

    def draw_gear(self, rect):
        cx, cy = rect.center
        cy_a = self.ty(cy)
        r = max(4, rect.width // 2 - int(5 * self.sc))
        arcade.draw_circle_outline(cx, cy_a, r, TXT_MAIN,
                                   border_width=max(1, int(3*self.sc)),
                                   num_segments=32)
        arcade.draw_circle_outline(cx, cy_a, max(2, r//2), TXT_MAIN,
                                   border_width=max(1, int(3*self.sc)),
                                   num_segments=32)
        for i in range(8):
            ang = i * (math.pi / 4)
            ex = cx + math.cos(ang) * (r + 2)
            ey_a = cy_a + math.sin(ang) * (r + 2)
            arcade.draw_circle_filled(int(ex), int(ey_a),
                                      max(1, int(4*self.sc)), TXT_MAIN,
                                      num_segments=16)

    # --- НАСТРОЙКИ ---
    def draw_settings(self, mx, my):
        sc = self.sc
        arcade.draw_lbwh_rectangle_filled(0, 0, self.vw, self.vh, (5, 5, 8, 220))

        self.draw_rect_f(self.r_settings_bg, CARD_BG, radius=16)
        self.draw_rect_o(self.r_settings_bg, CARD_BORDER, width=2, radius=16)

        self.draw_text_center("SETTINGS", self.r_settings_bg.centerx,
                              self.r_settings_bg.top + int(50*sc),
                              self.fs(46), TXT_MAIN)

        self.draw_text_tl("FPS LIMIT", self.b_fps_30.left,
                          self.b_fps_30.top - int(32*sc), self.fs(22), TXT_SUB)

        fps_btns = [(self.b_fps_30, "30", 30), (self.b_fps_60, "60", 60),
                    (self.b_fps_120, "120", 120), (self.b_fps_inf, "MAX", 0)]
        for r, txt, val in fps_btns:
            col = BTN_ACTIVE if self.fps_limit == val else CARD_BG
            self.draw_rect_f(r, col, radius=8)
            self.draw_rect_o(r, TXT_MAIN, width=2, radius=8)
            self.draw_text_center(txt, r.centerx, r.centery, self.fs(20), TXT_MAIN)

        self.draw_text_tl("GRAPHICS", self.b_gfx_low.left,
                          self.b_gfx_low.top - int(32*sc), self.fs(22), TXT_SUB)

        gfx_btns = [(self.b_gfx_low, "LOW", 0), (self.b_gfx_med, "MEDIUM", 1),
                    (self.b_gfx_high, "HIGH", 2)]
        for r, txt, val in gfx_btns:
            col = BTN_ACTIVE if self.gfx_level == val else CARD_BG
            self.draw_rect_f(r, col, radius=8)
            self.draw_rect_o(r, TXT_MAIN, width=2, radius=8)
            self.draw_text_center(txt, r.centerx, r.centery, self.fs(18), TXT_MAIN)

        self.draw_text_center(f"PRESTIGE CORES: {self.prestige_cores}",
                              self.r_settings_bg.centerx,
                              self.b_reset.top - int(70*sc),
                              self.fs(20), NEON_PURPLE)
        self.draw_text_center(f"INCOME MULTIPLIER: x{self.prestige_mult:.1f}",
                              self.r_settings_bg.centerx,
                              self.b_reset.top - int(38*sc),
                              self.fs(20), NEON_PURPLE)

        self.draw_rect_f(self.b_reset, (180, 50, 50), radius=8)
        self.draw_text_center("RESET DATA", self.b_reset.centerx,
                              self.b_reset.centery, self.fs(18), TXT_MAIN)

        self.draw_rect_f(self.b_close, NEON_PINK, radius=8)
        self.draw_text_center("BACK", self.b_close.centerx,
                              self.b_close.centery, self.fs(20), TXT_MAIN)

    # --- ОСНОВНАЯ ОТРИСОВКА ---
    def on_draw(self):
        self.clear(BG_DARK)
        self.camera.use()
        sc = self.sc

        # сетка
        if self.gfx_level > 0:
            for x in range(0, self.vw, 50):
                arcade.draw_line(x, 0, x, self.vh, (22, 26, 38), 1)
            for y in range(0, self.vh, 50):
                arcade.draw_line(0, y, self.vw, y, (22, 26, 38), 1)

        # верхняя панель
        self.draw_rect_f(self.r_fps, CARD_BG, radius=8)
        self.draw_text_center(str(int(arcade.get_fps())),
                              self.r_fps.centerx, self.r_fps.centery,
                              self.fs(20), TXT_SUB)

        self.draw_rect_f(self.r_snd, CARD_BG, radius=8)
        s_col = NEON_CYAN if self.snd_on else TXT_SUB
        self.draw_text_center("SOUND: ON" if self.snd_on else "SOUND: OFF",
                              self.r_snd.centerx, self.r_snd.centery,
                              self.fs(18), s_col)

        self.draw_rect_f(self.r_fs, CARD_BG, radius=8)
        fs_text = "FULLSCREEN" if not self.is_fullscreen else "WINDOWED"
        self.draw_text_center(fs_text, self.r_fs.centerx, self.r_fs.centery,
                              self.fs(17), TXT_MAIN)

        self.draw_gear(self.r_gear)

        # счёт
        self.draw_text_center(fmt(self.score), self.vw//2, int(80*sc),
                              self.fs(64), TXT_MAIN)

        if self.combo > 1.0:
            c_col = NEON_PINK if self.combo > 3.0 else NEON_CYAN
            self.draw_text_center(f"COMBO x{self.combo:.2f}",
                                  self.vw//2, int(140*sc),
                                  self.fs(30), c_col)

        if self.buff_timer > 0:
            self.draw_text_center(
                f"BONUS x{self.buff_mult} ({int(self.buff_timer)}s)",
                self.vw//2, int(180*sc), self.fs(26), NEON_GOLD)

        # ядро
        pulse_size = int(220 * sc * (1 + self.core_pulse * 0.05))
        r_radius = pulse_size // 2

        if self.gfx_level > 0:
            glow_color = (NEON_GOLD if self.buff_timer > 0
                          else (NEON_PURPLE if self.prestige_cores > 0 else NEON_CYAN))
            for i in range(4, 0, -1):
                gr = max(10, int(250 * sc) - i * int(12 * sc))
                arcade.draw_circle_filled(
                    self.core_center[0], self.ty(self.core_center[1]),
                    gr, (*glow_color, 12), num_segments=64)

        main_col = (NEON_GOLD if self.buff_timer > 0
                    else (NEON_PURPLE if self.prestige_cores > 0 else NEON_CYAN))

        self.draw_circle(self.core_center[0], self.core_center[1], r_radius, CARD_BG)
        self.draw_circle_outline(self.core_center[0], self.core_center[1],
                                 r_radius, main_col, width=max(2, int(5*sc)))

        self.draw_text_center("F", self.core_center[0], self.core_center[1],
                              self.fs(90), main_col)
        self.draw_text_center(
            "+ " + fmt(self.pwr * self.combo * self.buff_mult * self.prestige_mult),
            self.core_center[0], self.core_center[1] + int(70*sc),
            self.fs(22), TXT_SUB)

        # золотой бонус
        if self.golden_active:
            gr = max(10, int(25*sc))
            self.draw_circle(self.golden_rect.centerx, self.golden_rect.centery,
                             gr, NEON_GOLD)
            self.draw_circle(self.golden_rect.centerx, self.golden_rect.centery,
                             gr//2, (255, 255, 255))

        # нижняя панель
        self.draw_rect_f(self.r_panel, CARD_BG, radius=12)
        self.draw_rect_o(self.r_panel, CARD_BORDER, width=2, radius=12)

        mx, my = self._mx_pygame, self._my_pygame

        # кнопка улучшения клика
        p_ok = self.score >= self.p_cost
        p_col = BTN_BUY if p_ok else BTN_DISABLED
        if self.b_pwr.collidepoint(mx, my) and p_ok:
            p_col = (60, 255, 150)
        self.draw_rect_f(self.b_pwr, p_col, radius=10)
        self.draw_text_center("UPGRADE CLICK", self.b_pwr.centerx,
                              self.b_pwr.top + int(17*sc), self.fs(19), TXT_MAIN)
        self.draw_text_center(f"Cost: {fmt(self.p_cost)}", self.b_pwr.centerx,
                              self.b_pwr.top + int(38*sc), self.fs(16), BG_DARK)

        # кнопка автокликера
        a_ok = self.score >= self.a_cost
        a_col = BTN_BUY if a_ok else BTN_DISABLED
        if self.b_aut.collidepoint(mx, my) and a_ok:
            a_col = (60, 255, 150)
        self.draw_rect_f(self.b_aut, a_col, radius=10)
        self.draw_text_center("AUTO-CLICKER", self.b_aut.centerx,
                              self.b_aut.top + int(17*sc), self.fs(19), TXT_MAIN)
        self.draw_text_center(f"Cost: {fmt(self.a_cost)}", self.b_aut.centerx,
                              self.b_aut.top + int(38*sc), self.fs(16), BG_DARK)

        # статистика
        stats_y = self.r_panel.top + int(18*sc)
        self.draw_text_tl(f"Clicks: {fmt(self.clicks)}",
                          self.r_panel.left + int(25*sc), stats_y,
                          self.fs(17), TXT_SUB)
        self.draw_text_tl(f"Auto: {fmt(self.cps)}/sec",
                          self.r_panel.right - int(160*sc), stats_y,
                          self.fs(17), TXT_SUB)

        # престиж
        cost = self.get_prestige_cost()
        self.draw_rect_f(self.b_prestige, CARD_BG, radius=8)

        if self.score >= cost:
            p_col = NEON_PURPLE
            if self.b_prestige.collidepoint(mx, my):
                p_col = (220, 100, 255)
            self.draw_rect_f(self.b_prestige, p_col, radius=8)
            self.draw_text_center(
                f"PRESTIGE (+1 CORE) x{self.prestige_mult:.0f}",
                self.b_prestige.centerx, self.b_prestige.centery,
                self.fs(19), TXT_MAIN)
        else:
            need = cost - self.score
            self.draw_text_center(
                f"NEXT PRESTIGE IN {fmt(need)}",
                self.b_prestige.centerx, self.b_prestige.centery,
                self.fs(17), TXT_SUB)

        self.draw_text_center(
            f"MULT: x{self.prestige_mult:.1f}",
            self.b_prestige.centerx, self.b_prestige.bottom + int(14*sc),
            self.fs(17), NEON_CYAN)

        # эффекты
        for p in self.particles:
            p.draw()
        for ft in self.floating_texts:
            ft.draw(sc)

        # настройки поверх всего
        if self.state == "settings":
            self.draw_settings(mx, my)

    # --- ОБНОВЛЕНИЕ ЛОГИКИ ---
    def on_update(self, delta_time):
        now = time.monotonic()
        if now - self.save_timer > 10:
            self.save_game()
            self.save_timer = now

        dt = delta_time * 60

        if self.state == "playing":
            if self.combo_timer > 0:
                self.combo_timer -= delta_time
                if self.combo_timer <= 0:
                    self.combo = 1.0

            if self.buff_timer > 0:
                self.buff_timer -= delta_time
                if self.buff_timer <= 0:
                    self.buff_mult = 1

            if self.cps > 0:
                self.score += self.cps * self.prestige_mult * delta_time

            if not self.golden_active:
                self.golden_next_timer -= delta_time
                if self.golden_next_timer <= 0:
                    self.golden_active = True
                    self.golden_timer = 6.0
                    self.spawn_golden()
            else:
                self.golden_timer -= delta_time
                if self.golden_timer <= 0:
                    self.golden_active = False
                    self.golden_next_timer = random.uniform(40.0, 80.0)

        if self.core_pulse > 0:
            self.core_pulse = max(0.0, self.core_pulse - 0.1 * dt)

        for p in self.particles:
            p.update(dt)
        self.particles = [p for p in self.particles if p.life > 0]

        for ft in self.floating_texts:
            ft.update(dt)
        self.floating_texts = [ft for ft in self.floating_texts if ft.life > 0]

    # --- КЛАВИАТУРА ---
    def on_key_press(self, key, modifiers):
        if key == arcade.key.ESCAPE and self.state == "settings":
            self.state = "playing"
        elif key == arcade.key.F11:
            self.toggle_fullscreen()

    # --- СПАВН ЗОЛОТОГО БОНУСА ---
    def spawn_golden(self):
        sc = self.sc
        gr_sz = int(40 * sc)
        cx = self.core_center[0]
        min_gap = int(250 * sc)

        left_min = int(40 * sc)
        left_max = max(left_min + 10, cx - min_gap)
        right_min = min(self.vw - int(40 * sc) - gr_sz, cx + min_gap)
        right_max = max(right_min + 10, self.vw - int(40 * sc) - gr_sz)

        if random.choice([True, False]):
            gx = random.randint(left_min, left_max)
        else:
            gx = random.randint(right_min, right_max)

        gy = random.randint(int(140 * sc),
                            max(int(160 * sc), self.vh - int(220 * sc)))
        self.golden_rect = pygame.Rect(gx, gy, gr_sz, gr_sz)


# --- ТОЧКА ВХОДА ---
def main():
    # 1) Включаем сбор статистики для arcade.get_fps() (Arcade 3.x)
    arcade.enable_timings()

    # 3) Окно с гарантированным сохранением при закрытии
    window = GameWindow(1280, 720, "Neon Token Clicker HD", resizable=True)
    game = GameView(window)
    window._game_view = game
    window.show_view(game)
    arcade.run()


if __name__ == "__main__":
    main()
