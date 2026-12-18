# Cobblemon Avatar Setup, made by bim https://granbull.carrd.co/
import base64
import copy
import datetime
import functools
import gzip
import json
import math
import os
import re
import shutil
import struct
import sys
import uuid
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, colorchooser

def fix_instruction_script(expr):
    if not isinstance(expr, str):
        return expr

    expr = re.sub(r'[^\x00-\x7F]+', '', expr)
    expr = expr.replace('\n', ' ').replace('\r', ' ').replace('\\', '')
    expr = expr.strip()
    if not expr:
        return ""

    # e.g. q.has_entity ? { q.sound('wing_flap.medium'); }; -> KeySound('wing_flap.medium');
    expr = re.sub(r'.+?\s*\?\s*{\s*(.+?)\s*;?\s*}\s*;?', r'\1;', expr)

    expr = expr.replace("q.sound", "KeySound")

    expr = re.sub(r'(?<![a-zA-Z0-9_.])time\b', 'q.anim_time', expr)
    expr = re.sub(r'\b(?:q\.|query\.)?life_time\b', 'q.anim_time', expr, flags=re.IGNORECASE)

    expr = expr.replace('&&', ' and ')
    expr = expr.replace('||', ' or ')
    expr = expr.replace('!=', ' ~= ')

    expr = re.sub(r'!\s*0\b', '1', expr)
    expr = re.sub(r'!\s*1\b', '0', expr)
    expr = re.sub(r'!(?!=)', ' not ', expr)

    expr = re.sub(r'\bq\.', 'q.', expr, flags=re.IGNORECASE)
    expr = re.sub(r'\bquery\.', 'query.', expr, flags=re.IGNORECASE)
    expr = re.sub(r'\bv\.', 'v.', expr, flags=re.IGNORECASE)
    expr = re.sub(r'\bvariable\.', 'variable.', expr, flags=re.IGNORECASE)

    expr = expr.strip()
    if expr and not expr.endswith(';') and not expr.endswith('}'):
        expr += ';'

    return expr


@functools.lru_cache(maxsize=1024)
def fix_math_expr(expr):
    if not isinstance(expr, str): return expr

    stripped = expr.strip()
    try:
        float(stripped)
        return stripped
    except ValueError:
        pass

    expr = re.sub(r'[^\x00-\x7F]+', '', expr)

    expr = expr.replace('\n', ' ').replace('\r', ' ')
    expr = expr.replace('\\', '')
    expr = deoptimize_math_expr(expr)

    expr = re.sub(r'(?<![=<>!~])=(?!=).*', '', expr)

    expr = re.sub(r'^\s*\+', '', expr)
    expr = re.sub(r'([+\-*/<>=(,])\s*\+', r'\1', expr)
    
    expr = re.sub(r'^\s*-(?=[a-zA-Z(])', '0-', expr)

    # Fix missing operators causing "unexpected symbol 287 (ğ)" (Token ID 287 is <number>, thanks kcin)
    expr = re.sub(r'\)\s*(?=[0-9]|q\.|math\.|v\.|query\.)', ') + ', expr)
    expr = re.sub(r'([0-9])\s*(?=q\.|math\.|v\.|query\.)', r'\1 + ', expr)
    expr = re.sub(r'([0-9])\s*(?=\()', r'\1 * ', expr)
    
    expr = re.sub(r'([+\-*/])\s*\)', ')', expr)

    expr = re.sub(r'(?<![a-zA-Z0-9_.])time\b', 'q.anim_time', expr)
    expr = re.sub(r'\b(?:q\.|query\.)?life_time\b', 'q.anim_time', expr, flags=re.IGNORECASE)
    
    expr = expr.replace('&&', ' and ')
    expr = expr.replace('||', ' or ')
    expr = expr.replace('!=', ' ~= ')
    
    expr = re.sub(r'!\s*0\b', '1', expr)
    expr = re.sub(r'!\s*1\b', '0', expr)
    expr = re.sub(r'!(?!=)', ' not ', expr)
    
    expr = re.sub(r'([0-9]+\.[0-9]+)\.([0-9]+)', r'\1\2', expr)
    
    # UGLY HARDCODING BLOCK!!!
    # Fixes SPECIFICALLY Vulpix's ground_run tail_left2_3 keyframe.
    expr = re.sub(r'\b30\s+0\b', '30.0', expr)
    # Fixes Bronzong's sleep arm_right3 keyframe.
    expr = re.sub(r'math\.clampq\.r\.input_right\(18\)\s*\+\s*\(q\.r\.velocity_right\(8\),\s*-1,\s*0\)', 'math.clamp(q.r.input_right(18) + q.r.velocity_right(8), -1, 0)', expr)
    # Fixes Cyndaquil line and Blaziken's fire from rotating side to side
    expr = re.sub(r'-\s*1\s*\)\s*\+\s*[0-9.]+\s*\*\s*\([^\n\r]*', '', expr)

    if '?' in expr and ':' in expr:
        expr = re.sub(r'\s*\?\s*', ' and ', expr)
        expr = re.sub(r'\s*:\s*', ' or ', expr)
        
    expr = re.sub(r'(q\.r\.[a-zA-Z0-9_]+)(?![a-zA-Z0-9_.]|\()', r'\g<1>()', expr)
    expr = re.sub(r'\b(math\.random)(?![a-zA-Z0-9_]|\()', r'\g<1>()', expr, flags=re.IGNORECASE)
    
    expr = re.sub(r',\s*-\s*,', ', 0,', expr)
    expr = re.sub(r',\s*\+\s*,', ', 0,', expr)
    
    expr = re.sub(r',\s*[-+]?\s*\)', ', 0)', expr)
    
    expr = re.sub(r'\b(?:math|ath|mth|mah|mat)\.(sin|cos|clamp|abs|pi|random|round|ceil|floor|min|max|pow|sqrt|exp|mod|fmod)\b', lambda m: f"Math.{m.group(1).lower()}" if m.group(1).lower() in ['sin', 'cos'] else f"math.{m.group(1).lower()}", expr, flags=re.IGNORECASE)
    
    expr = re.sub(r'\b(math\.(?:sin|cos|clamp|abs|pi|random|round|ceil|floor|min|max|pow|sqrt|exp|mod|fmod))(?=q\.|math\.|v\.|query\.)', r'\1(', expr, flags=re.IGNORECASE)

    expr = re.sub(r'\bq\.', 'q.', expr, flags=re.IGNORECASE)
    expr = re.sub(r'\bquery\.', 'query.', expr, flags=re.IGNORECASE)
    expr = re.sub(r'\bv\.', 'v.', expr, flags=re.IGNORECASE)
    expr = re.sub(r'\bvariable\.', 'variable.', expr, flags=re.IGNORECASE)

    open_count = 0
    res = []
    for char in expr:
        if char == '(':
            open_count += 1
            res.append(char)
        elif char == ')':
            if open_count > 0:
                open_count -= 1
                res.append(char)
        else:
            res.append(char)
    expr = ''.join(res)
    if open_count > 0:
        expr += ')' * open_count

    expr = re.sub(r'([+\-*/<>=(,]\s*)+$', '', expr)
    
    return expr.strip()

RAD_FACTOR = "0.0174532925199433"
ANIM_TIME_FAST = "select(2,...):getTime()"
_FAST_TIME_RE = re.compile(r'select\(\s*2\s*,\s*\.\.\.\s*\)\s*:\s*getTime\(\s*\)')
_FAST_TRIG_RE = re.compile(r'\bmath\.(sin|cos)\(\s*' + re.escape(RAD_FACTOR) + r'\s*\*\s*\(', re.IGNORECASE)
_SLOW_TRIG_RE = re.compile(r'\bMath\.(sin|cos)\(')


def _close_paren(expr, start):
    depth, j = 1, start
    while j < len(expr) and depth > 0:
        if expr[j] == '(':
            depth += 1
        elif expr[j] == ')':
            depth -= 1
        j += 1
    return None if depth else j


def deoptimize_math_expr(expr):
    if not isinstance(expr, str):
        return expr
    expr = _FAST_TIME_RE.sub('q.anim_time', expr)
    while True:
        m = _FAST_TRIG_RE.search(expr)
        if not m:
            return expr
        end = _close_paren(expr, m.end())
        if end is None or end >= len(expr) or expr[end] != ')':
            return expr
        inner = expr[m.end():end - 1]
        expr = f"{expr[:m.start()]}Math.{m.group(1).lower()}({inner}){expr[end + 1:]}"


def _inline_trig(expr):
    out, i = [], 0
    while True:
        m = _SLOW_TRIG_RE.search(expr, i)
        if not m:
            out.append(expr[i:])
            break
        start = m.end()
        j = _close_paren(expr, start)
        if j is None:
            out.append(expr[i:])
            break
        out.append(expr[i:m.start()])
        out.append(f"math.{m.group(1)}({RAD_FACTOR}*({_inline_trig(expr[start:j - 1])}))")
        i = j
    return ''.join(out)


@functools.lru_cache(maxsize=1024)
def optimize_math_expr(expr):
    if not isinstance(expr, str):
        return expr
    try:
        float(expr.strip())
        return expr
    except ValueError:
        pass
    expr = re.sub(r'\b(?:q|query)\.anim_time\b', ANIM_TIME_FAST, expr)
    return _inline_trig(expr)


global_fix_math_expr = fix_math_expr


def global_search_outliner(uuid_to_name, nodes, current_path, search_target):
    for node in nodes:
        if isinstance(node, dict):
            name = node.get("name", "")
            if not name and "uuid" in node:
                name = uuid_to_name.get(node["uuid"], "")
                
            name = str(name)
            new_path = current_path + [name]
            if name.strip().lower() == search_target.strip().lower():
                return new_path
            
            children = node.get("children", [])
            if isinstance(children, list) and children:
                result = global_search_outliner(uuid_to_name, children, new_path, search_target)
                if result:
                    return result
    return None


def format_anim_ref(name):
    if not name:
        return ""
    name = str(name).strip()
    if not name or name == "nil":
        return ""
    if name.startswith("animations[") or name.startswith("animations.") or name.startswith("{"):
        return name
    return f"animations[config.modelname].{name}"


def extract_anim_name(expr):
    if not expr:
        return ""
    expr = str(expr).strip()
    if expr == "nil":
        return ""
    m = re.match(r'^animations(?:\[[^\]]+\]|\.[a-zA-Z0-9_]+)\.(.+)$', expr)
    if m:
        return m.group(1)
    return expr


def split_lua_args(arg_str):
    args = []
    curr = []
    depth = 0
    in_quote = False
    quote_char = ''
    for char in arg_str:
        if in_quote:
            curr.append(char)
            if char == quote_char:
                in_quote = False
        elif char in ('"', "'"):
            in_quote = True
            quote_char = char
            curr.append(char)
        elif char in ('(', '[', '{'):
            depth += 1
            curr.append(char)
        elif char in (')', ']', '}'):
            depth -= 1
            curr.append(char)
        elif char == ',' and depth == 0:
            args.append("".join(curr).strip())
            curr = []
        else:
            curr.append(char)
    if curr:
        args.append("".join(curr).strip())
    return args


def fmt_num(val):
    try:
        f = float(val)
        return str(int(f)) if f.is_integer() else str(f)
    except Exception:
        return str(val)


def get_unique_quirk_name(base_name, existing_names):
    if not base_name:
        return "quirk1"
    existing_lower = {name.lower() for name in existing_names if name}
    if base_name.lower() not in existing_lower:
        return base_name
    
    m = re.search(r'^(.*?)(\d+)$', base_name)
    if m:
        stem = m.group(1)
        start_num = int(m.group(2)) + 1
    else:
        stem = base_name
        start_num = 2
        
    num = start_num
    while f"{stem}{num}".lower() in existing_lower:
        num += 1
    return f"{stem}{num}"


class MockVar(float):
    def __new__(cls, val=0.0):
        return super().__new__(cls, val)
    def __getattr__(self, name):
        return self
    def __getitem__(self, name):
        return self
    def __call__(self, *args, **kwargs):
        return self


class QObj:
    def __init__(self, t):
        self.anim_time = t
        self.life_time = t
        self.r = MockVar()
    def __getattr__(self, name):
        return MockVar()
    def __call__(self, *args, **kwargs):
        return MockVar()


class MolangContext:
    def __init__(self, t):
        self.q = QObj(t)
        self.query = self.q
        self.Math = self
        self.math = self
        self.v = MockVar()
        self.variable = self.v
        self.pi = math.pi

    def sin(self, a): return math.sin(math.radians(a))
    def cos(self, a): return math.cos(math.radians(a))
    def tan(self, a): return math.tan(math.radians(a))
    def asin(self, a): return math.degrees(math.asin(max(-1.0, min(1.0, a))))
    def acos(self, a): return math.degrees(math.acos(max(-1.0, min(1.0, a))))
    def atan2(self, y, x): return math.degrees(math.atan2(y, x))
    def abs(self, a): return abs(a)
    def clamp(self, v, mn, mx): return max(mn, min(mx, v))
    def min(self, a, b): return min(a, b)
    def max(self, a, b): return max(a, b)
    def floor(self, a): return math.floor(a)
    def ceil(self, a): return math.ceil(a)
    def round(self, a): return round(a)
    def pow(self, a, b): return math.pow(a, b)
    def mod(self, a, b): return a % b
    def fmod(self, a, b): return math.fmod(a, b)
    def sqrt(self, a): return math.sqrt(max(0.0, a))
    def exp(self, a): return math.exp(a)
    def lerp(self, a, b, t): return a + (b - a) * t
    def sign(self, a): return 1.0 if a > 0 else (-1.0 if a < 0 else 0.0)
    def trunc(self, a): return float(int(a))
    def random(self, *args): return 0.0
    def KeySound(self, *args, **kwargs): return 0.0


def eval_molang_val(val, t, default_val=0.0):
    if not isinstance(val, str):
        return float(val) if val is not None else default_val
    try:
        return float(val)
    except ValueError:
        pass

    clean_expr = global_fix_math_expr(val)
    ctx = MolangContext(t)
    safe_globals = {
        '__builtins__': None,
        'Math': ctx,
        'math': ctx,
        'q': ctx.q,
        'query': ctx.query,
        'v': ctx.v,
        'variable': ctx.variable,
        'KeySound': ctx.KeySound
    }
    try:
        res = eval(_compiled_expr(clean_expr), safe_globals)
        return float(res)
    except Exception:
        try:
            fallback = re.sub(r'KeySound\([^)]*\)', '0', clean_expr)
            res = eval(_compiled_expr(fallback), safe_globals)
            return float(res)
        except Exception:
            return default_val


@functools.lru_cache(maxsize=4096)
def _compiled_expr(expr):
    return compile(expr, "<molang>", "eval")


def has_math_expr(val):
    if not isinstance(val, str):
        return False
    try:
        float(val)
        return False
    except ValueError:
        return any(c in val for c in ('+', '*', '/', '(', ')', '?')) or any(k in val.lower() for k in ('math', 'query', 'q.', 'v.', 'sin', 'cos', 'clamp', 'anim_time', 'time'))


def extract_trig_args(expr):
    args = []
    matches = re.finditer(r'\b(?:Math|math)?\.?(?:sin|cos)\s*\(', expr, re.IGNORECASE)
    for m in matches:
        start_idx = m.end()
        depth = 1
        i = start_idx
        while i < len(expr) and depth > 0:
            if expr[i] == '(': depth += 1
            elif expr[i] == ')': depth -= 1
            i += 1
        if depth == 0:
            arg = expr[start_idx:i-1].strip()
            args.append(arg)
    return args


def get_expr_frequencies(expr):
    expr = deoptimize_math_expr(expr)
    freqs = []
    m1 = re.findall(r'(?:q|query)\.anim_time\s*\*\s*90\s*\*\s*([0-9.]+)', expr)
    for f in m1: freqs.append(float(f))
    m2 = re.findall(r'90\s*\*\s*([0-9.]+)\s*\*\s*(?:q|query)\.anim_time', expr)
    for f in m2: freqs.append(float(f))
    m3 = re.findall(r'(?:q|query)\.anim_time\s*\*\s*([0-9.]+)', expr)
    for f in m3:
        val = float(f)
        if val != 90.0:
            freqs.append(val / 90.0)

    for arg in extract_trig_args(expr):
        try:
            v1 = eval_molang_val(arg, 1.0)
            v0 = eval_molang_val(arg, 0.0)
            deg_per_sec = abs(v1 - v0)
            if deg_per_sec > 1e-4:
                freqs.append(deg_per_sec / 90.0)
        except Exception:
            pass

    return freqs


def _heuristic_loop_length(anim):
    existing_len = anim.get('length', 0)
    all_freqs = []
    animators = anim.get('animators', {})
    items = list(animators.values()) if isinstance(animators, dict) else (animators or [])

    max_non_math_t = 0
    has_math = False
    for a in items:
        for kf in a.get('keyframes', []):
            t = kf.get('time', 0)
            kf_has_math = False
            for dp in kf.get('data_points', []):
                for v in dp.values():
                    if has_math_expr(v):
                        has_math = True
                        kf_has_math = True
                        all_freqs.extend(get_expr_frequencies(v))
            if not kf_has_math:
                max_non_math_t = max(max_non_math_t, t)

    if not has_math:
        return existing_len

    significant_freqs = [f for f in all_freqs if f >= 0.05]
    freqs_to_use = significant_freqs if significant_freqs else all_freqs

    if not freqs_to_use:
        return existing_len if existing_len > 0.05 else 4.0

    candidates = [0.5, 1.0, 4/3, 1.5, 2.0, 8/3, 3.0, 4.0, 5.0, 6.0, 8.0, 12.0, 16.0]
    math_T = None
    for T in candidates:
        all_int = True
        for f in freqs_to_use:
            cycles = T * f / 4.0
            if abs(cycles - round(cycles)) > 0.02:
                all_int = False
                break
        if all_int:
            math_T = round(T, 5)
            break
    if math_T is None:
        math_T = 4.0

    if max_non_math_t > math_T:
        return existing_len if existing_len > 0.05 else max_non_math_t

    is_loop = anim.get('loop') == 'loop' or anim.get('name', '').endswith(('_idle', '_walk', '_run', '_fly', '_swim', '_dive')) or anim.get('name', '') == 'sleep'

    if is_loop and existing_len > 0.05:
        multiple = existing_len / math_T
        if abs(multiple - round(multiple)) < 0.02 and round(multiple) > 1:
            return math_T
        if math_T >= existing_len:
            return existing_len
        if max_non_math_t <= 0.01:
            return math_T

    return math_T if math_T else (existing_len if existing_len > 0.05 else 4.0)


LOOP_TOLERANCE = 0.02
LOOP_GRID = 48
LOOP_MIN_PERIOD = 1 / 12
LOOP_MAX_PERIOD = 16.0
LOOP_NAMES = ('_idle', '_walk', '_run', '_fly', '_swim', '_dive')


def _motion_channels(anim):
    animators = anim.get('animators', {})
    items = list(animators.values()) if isinstance(animators, dict) else (animators or [])
    groups, has_math, max_non_math_t, has_effects = [], False, 0.0, False
    for a in items:
        if not isinstance(a, dict):
            continue
        by_ch = {}
        for kf in a.get('keyframes', []):
            if not isinstance(kf, dict):
                continue
            if kf.get('channel') not in ('rotation', 'position', 'scale'):
                has_effects = True
                continue
            by_ch.setdefault(kf['channel'], []).append(kf)
            kf_math = any(has_math_expr(v) for dp in kf.get('data_points', []) if isinstance(dp, dict) for v in dp.values())
            has_math = has_math or kf_math
            if not kf_math:
                max_non_math_t = max(max_non_math_t, float(kf.get('time', 0) or 0))
        groups.extend(by_ch.values())
    return groups, has_math, max_non_math_t, has_effects


def _motion_sampler(groups):
    cache = {}
    def f(t):
        key = round(t, 6)
        v = cache.get(key)
        if v is None:
            v = []
            for kfs in groups:
                val = eval_channel_at_time(kfs, t)
                v.extend((val['x'], val['y'], val['z']))
            cache[key] = v
        return v
    return f


def _same_motion(a, b):
    return all(abs(x - y) <= LOOP_TOLERANCE for x, y in zip(a, b))


def _smallest_period(f, hint_periods=()):
    g = 1.0 / LOOP_GRID
    first = f(0.0)
    if all(_same_motion(first, f(i * g)) for i in range(1, int(2 * LOOP_GRID) + 1)):
        return None
    candidates = {round(k * g, 6) for k in range(int(LOOP_MIN_PERIOD * LOOP_GRID), int(LOOP_MAX_PERIOD * LOOP_GRID) + 1)}
    for p in hint_periods:
        if p >= LOOP_MIN_PERIOD:
            k = 1
            while k * p <= LOOP_MAX_PERIOD + 1e-9:
                candidates.add(round(k * p, 6))
                k += 1
    for T in sorted(candidates):
        if not _same_motion(first, f(T)):
            continue
        steps = int(max(T, 1.0) * LOOP_GRID) + 1
        if all(_same_motion(f(i * g), f(i * g + T)) for i in range(steps)):
            return T
    return None


def _smallest_divisor_period(f, length):
    n = max(12, int(math.ceil(round(length * LOOP_GRID) / 12.0)) * 12)
    vals = [f(length * i / n) for i in range(n)]
    if all(_same_motion(vals[0], v) for v in vals):
        return length
    for k in sorted((k for k in range(2, n + 1) if n % k == 0), reverse=True):
        if length / k < LOOP_MIN_PERIOD:
            continue
        s = n // k
        if all(_same_motion(vals[i], vals[(i + s) % n]) for i in range(n)):
            return round(length / k, 5)
    return length


def calculate_loop_length(anim):
    existing_len = float(anim.get('length', 0) or 0)
    groups, has_math, max_non_math_t, has_effects = _motion_channels(anim)
    if not has_math:
        return existing_len
    name = anim.get('name', '')
    is_loop = anim.get('loop') == 'loop' or name.endswith(LOOP_NAMES) or name == 'sleep'
    if not is_loop or has_effects:
        return existing_len if existing_len > 0.05 else _heuristic_loop_length(anim)
    f = _motion_sampler(groups)
    if max_non_math_t <= 0.01:
        hints = []
        for kfs in groups:
            for kf in kfs:
                for dp in kf.get('data_points', []):
                    if isinstance(dp, dict):
                        for v in dp.values():
                            if has_math_expr(v):
                                hints.extend(4.0 / fr for fr in get_expr_frequencies(v) if fr > 1e-6)
        period = _smallest_period(f, hints)
        if period and (existing_len <= 0.05 or period <= existing_len + 1e-6):
            return round(period, 5)
    if existing_len > 0.05:
        return _smallest_divisor_period(f, existing_len)
    return _heuristic_loop_length(anim)


def eval_keyframe_dp(kf, t):
    ch = kf.get('channel', '')
    def_val = 1.0 if ch == 'scale' else 0.0
    dps = kf.get('data_points', [{}])
    dp = dps[0] if dps else {}
    return {
        'x': eval_molang_val(dp.get('x', def_val), t, def_val),
        'y': eval_molang_val(dp.get('y', def_val), t, def_val),
        'z': eval_molang_val(dp.get('z', def_val), t, def_val)
    }


def eval_channel_at_time(keyframes, t):
    ch = keyframes[0].get('channel', '') if keyframes else ''
    def_val = 1.0 if ch == 'scale' else 0.0
    if not keyframes:
        return {'x': def_val, 'y': def_val, 'z': def_val}
    if len(keyframes) == 1:
        return eval_keyframe_dp(keyframes[0], t)

    kfs = sorted(keyframes, key=lambda k: k.get('time', 0))
    if t <= kfs[0].get('time', 0):
        return eval_keyframe_dp(kfs[0], t)
    if t >= kfs[-1].get('time', 0):
        return eval_keyframe_dp(kfs[-1], t)

    for i in range(len(kfs) - 1):
        t0 = kfs[i].get('time', 0)
        t1 = kfs[i+1].get('time', 0)
        if t0 <= t <= t1:
            if abs(t1 - t0) < 1e-6:
                return eval_keyframe_dp(kfs[i], t)
            alpha = (t - t0) / (t1 - t0)
            v0 = eval_keyframe_dp(kfs[i], t)
            v1 = eval_keyframe_dp(kfs[i+1], t)
            return {
                'x': (1 - alpha) * v0['x'] + alpha * v1['x'],
                'y': (1 - alpha) * v0['y'] + alpha * v1['y'],
                'z': (1 - alpha) * v0['z'] + alpha * v1['z']
            }
    return eval_keyframe_dp(kfs[-1], t)


INTERPOLATION_MAP = {
    "linear": "linear",
    "smooth": "catmullrom",
    "catmullrom": "catmullrom",
    "bézier": "bezier",
    "bezier": "bezier",
    "step": "step"
}


# idk if I'll keep this, didn't have as much of an effect as I expected
# Changes the precision of the keyframes, leaves 2 houses by default (e.g. 3.14159 -> 3.14)
COORD_PRECISION = 2

def clean_coord(val, precision=COORD_PRECISION):
    if val is None:
        return '0'
    try:
        f = float(val)
        if abs(f) < 1e-6:
            return '0'
        if precision is not None:
            f = round(f, precision)
        if f == int(f):
            return str(int(f))
        prec = precision if precision is not None else 4
        r = round(f, prec)
        if r == int(r):
            return str(int(r))
        s = f'{r:.{prec}f}'.rstrip('0').rstrip('.')
        return s if s and s != '-0' else '0'
    except (ValueError, TypeError):
        return str(val)


def dps_equal(dp1, dp2):
    if len(dp1) != len(dp2):
        return False
    for p1, p2 in zip(dp1, dp2):
        if not (isinstance(p1, dict) and isinstance(p2, dict)):
            if p1 != p2:
                return False
            continue
        all_keys = set(p1.keys()) | set(p2.keys())
        for k in all_keys:
            if k in ('x', 'y', 'z'):
                if clean_coord(p1.get(k, '0')) != clean_coord(p2.get(k, '0')):
                    return False
            else:
                if str(p1.get(k, '')).strip() != str(p2.get(k, '')).strip():
                    return False
    return True


def prune_consecutive_keyframes(kfs):
    if len(kfs) < 3:
        return kfs
    pruned = []
    n = len(kfs)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and dps_equal(kfs[i].get('data_points', []), kfs[j + 1].get('data_points', [])):
            j += 1
        run_len = j - i + 1
        if run_len >= 3:
            first_kf = kfs[i]
            if first_kf.get('interpolation') in ('catmullrom', 'smooth', 'bezier'):
                first_kf = copy.deepcopy(first_kf)
                first_kf['interpolation'] = 'linear'
            pruned.append(first_kf)
            last_kf = kfs[j]
            pruned.append(last_kf)
        else:
            for k in range(i, j + 1):
                pruned.append(kfs[k])
        i = j + 1
    return pruned


def _kf_values(kf):
    dps = kf.get('data_points') or [{}]
    dp = dps[0] if isinstance(dps[0], dict) else {}
    try:
        return [float(dp.get(c, 0)) for c in ('x', 'y', 'z')]
    except (ValueError, TypeError):
        return None


def prune_linear_keyframes(kfs, tol=LOOP_TOLERANCE * 1.5):
    if len(kfs) < 3:
        return kfs
    vals = [_kf_values(k) for k in kfs]
    if any(v is None for v in vals):
        return kfs
    times = [float(k.get('time', 0) or 0) for k in kfs]
    kept, anchor = [kfs[0]], 0
    for j in range(2, len(kfs)):
        t0, t1 = times[anchor], times[j]
        fits = t1 - t0 > 1e-9
        for i in range(anchor + 1, j):
            if not fits:
                break
            a = (times[i] - t0) / (t1 - t0)
            fits = all(abs(vals[anchor][c] + (vals[j][c] - vals[anchor][c]) * a - vals[i][c]) <= tol for c in range(3))
        if not fits:
            kept.append(kfs[j - 1])
            anchor = j - 1
    kept.append(kfs[-1])
    return kept


def bake_animation_math(anim, rate=6, interpolation="linear"):
    anim_name = anim.get("name", "")
    if anim_name.endswith(('_idle', '_walk', '_run', '_fly', '_swim', '_dive')) or anim_name == "sleep":
        anim["loop"] = "loop"

    animators = anim.get('animators', {})
    if isinstance(animators, dict):
        animator_list = list(animators.values())
    else:
        animator_list = animators or []

    has_math = False
    for a in animator_list:
        for kf in a.get('keyframes', []):
            if kf.get('channel') in ['rotation', 'position', 'scale']:
                for dp in kf.get('data_points', []):
                    for v in dp.values():
                        if has_math_expr(v):
                            has_math = True
                            break
            if has_math: break
        if has_math: break

    if not has_math:
        return False, 0, 0

    duration = calculate_loop_length(anim)
    try:
        fps = float(rate)
        if fps <= 0: fps = 6.0
    except (ValueError, TypeError):
        fps = 6.0

    interp_clean = str(interpolation).strip().lower()
    interp_val = INTERPOLATION_MAP.get(interp_clean, "linear")

    num_frames = int(round(duration * fps))
    if num_frames < 1:
        num_frames = 1

    sample_times = [round(duration * i / num_frames, 5) for i in range(num_frames + 1)]

    anim['length'] = round(duration, 5)
    is_loop = anim.get('loop') == 'loop'

    total_baked_kfs = 0
    total_baked_channels = 0

    for animator in animator_list:
        keyframes = animator.get('keyframes', [])
        channel_kfs = {'rotation': [], 'position': [], 'scale': [], 'other': []}
        for kf in keyframes:
            ch = kf.get('channel')
            if ch in channel_kfs:
                channel_kfs[ch].append(kf)
            else:
                channel_kfs['other'].append(kf)

        new_kfs = list(channel_kfs['other'])

        for ch in ['rotation', 'position', 'scale']:
            kfs = channel_kfs[ch]
            if not kfs:
                continue

            ch_has_math = any(has_math_expr(v) for kf in kfs for dp in kf.get('data_points', []) for v in dp.values())

            if ch_has_math:
                for kf in kfs:
                    for dp in kf.get('data_points', []):
                        if isinstance(dp, dict):
                            for coord in ('x', 'y', 'z'):
                                v = dp.get(coord)
                                if isinstance(v, str) and has_math_expr(v):
                                    dp[coord] = fix_math_expr(v)

                baked_channel_kfs = []
                for st in sample_times:
                    val = eval_channel_at_time(kfs, st)
                    baked_channel_kfs.append({
                        'channel': ch,
                        'time': st,
                        'interpolation': interp_val,
                        'data_points': [{
                            'x': clean_coord(val['x']),
                            'y': clean_coord(val['y']),
                            'z': clean_coord(val['z'])
                        }],
                        'uuid': str(uuid.uuid4())
                    })

                if is_loop and len(baked_channel_kfs) > 1:
                    baked_channel_kfs[-1]['data_points'] = copy.deepcopy(baked_channel_kfs[0]['data_points'])

                baked_channel_kfs = prune_consecutive_keyframes(baked_channel_kfs)
                if interp_val == "linear":
                    baked_channel_kfs = prune_linear_keyframes(baked_channel_kfs)

                new_kfs.extend(baked_channel_kfs)
                total_baked_kfs += len(baked_channel_kfs)
                total_baked_channels += 1
            else:
                new_kfs.extend(kfs)

        animator['keyframes'] = sorted(new_kfs, key=lambda k: (k.get('time', 0), k.get('channel', '')))

    return True, total_baked_channels, total_baked_kfs


def bake_model_animations(model_data, rate=6, interpolation="linear"):
    animations = model_data.get('animations', [])
    report = []
    for anim in animations:
        changed, ch_count, kf_count = bake_animation_math(anim, rate=rate, interpolation=interpolation)
        if changed:
            report.append({
                'name': anim.get('name', 'unnamed'),
                'length': anim.get('length', 0),
                'channels': ch_count,
                'keyframes': kf_count
            })
    return report


def model_has_math_animations(model_data):
    if not isinstance(model_data, dict):
        return False
    animations = model_data.get('animations', [])
    if not isinstance(animations, list):
        return False
    for anim in animations:
        if not isinstance(anim, dict):
            continue
        animators = anim.get('animators', {})
        if isinstance(animators, dict):
            animator_list = list(animators.values())
        elif isinstance(animators, list):
            animator_list = animators
        else:
            animator_list = []
        for a in animator_list:
            if not isinstance(a, dict):
                continue
            for kf in a.get('keyframes', []):
                if not isinstance(kf, dict):
                    continue
                if kf.get('channel') in ['rotation', 'position', 'scale']:
                    for dp in kf.get('data_points', []):
                        if isinstance(dp, dict):
                            for v in dp.values():
                                if has_math_expr(v):
                                    return True
    return False


def is_identity_coord(val, ch):
    try:
        f = float(val)
        exp = 1.0 if ch == 'scale' else 0.0
        return abs(f - exp) < 1e-4
    except (ValueError, TypeError):
        return False


def is_channel_identity(kfs, ch):
    if not kfs: return True
    for kf in kfs:
        for dp in kf.get('data_points', []):
            if not isinstance(dp, dict): return False
            for ax in ('x', 'y', 'z'):
                if not is_identity_coord(dp.get(ax, '0' if ch != 'scale' else '1'), ch):
                    return False
    return True


def optimize_model_data(model_data):
    total_kfs_pruned = 0
    empty_animators_pruned = 0
    channels_pruned = 0

    for anim in model_data.get('animations', []):
        animators = anim.get('animators', {})
        if isinstance(animators, dict):
            to_del = []
            for anim_id, animator in animators.items():
                kfs = animator.get('keyframes', [])
                if not kfs:
                    to_del.append(anim_id)
                    continue

                for kf in kfs:
                    if kf.get('color') == -1:
                        del kf['color']
                    if kf.get('uniform') is False:
                        del kf['uniform']
                    for dp in kf.get('data_points', []):
                        if isinstance(dp, dict):
                            for ax in ('x', 'y', 'z'):
                                if ax in dp:
                                    dp[ax] = clean_coord(dp[ax])

                by_channel = {}
                other = []
                for kf in kfs:
                    ch = kf.get('channel')
                    if ch:
                        by_channel.setdefault(ch, []).append(kf)
                    else:
                        other.append(kf)

                new_all = list(other)
                for ch, ch_kfs in by_channel.items():
                    ch_kfs.sort(key=lambda k: k.get('time', 0))
                    if ch in ('rotation', 'position', 'scale'):
                        pruned = prune_consecutive_keyframes(ch_kfs)
                        total_kfs_pruned += (len(ch_kfs) - len(pruned))

                        if is_channel_identity(pruned, ch):
                            total_kfs_pruned += len(pruned)
                            channels_pruned += 1
                            continue

                        new_all.extend(pruned)
                    else:
                        new_all.extend(ch_kfs)

                new_all.sort(key=lambda k: (k.get('time', 0), k.get('channel', '')))
                animator['keyframes'] = new_all
                if not new_all:
                    to_del.append(anim_id)

            for anim_id in to_del:
                del animators[anim_id]
                empty_animators_pruned += 1

        elif isinstance(animators, list):
            new_list = []
            for animator in animators:
                kfs = animator.get('keyframes', [])
                if not kfs:
                    empty_animators_pruned += 1
                    continue

                for kf in kfs:
                    if kf.get('color') == -1:
                        del kf['color']
                    if kf.get('uniform') is False:
                        del kf['uniform']
                    for dp in kf.get('data_points', []):
                        if isinstance(dp, dict):
                            for ax in ('x', 'y', 'z'):
                                if ax in dp:
                                    dp[ax] = clean_coord(dp[ax])

                by_channel = {}
                other = []
                for kf in kfs:
                    ch = kf.get('channel')
                    if ch:
                        by_channel.setdefault(ch, []).append(kf)
                    else:
                        other.append(kf)

                new_all = list(other)
                for ch, ch_kfs in by_channel.items():
                    ch_kfs.sort(key=lambda k: k.get('time', 0))
                    if ch in ('rotation', 'position', 'scale'):
                        pruned = prune_consecutive_keyframes(ch_kfs)
                        total_kfs_pruned += (len(ch_kfs) - len(pruned))

                        if is_channel_identity(pruned, ch):
                            total_kfs_pruned += len(pruned)
                            channels_pruned += 1
                            continue

                        new_all.extend(pruned)
                    else:
                        new_all.extend(ch_kfs)

                new_all.sort(key=lambda k: (k.get('time', 0), k.get('channel', '')))
                animator['keyframes'] = new_all
                if new_all:
                    new_list.append(animator)
                else:
                    empty_animators_pruned += 1
            anim['animators'] = new_list

    return total_kfs_pruned, empty_animators_pruned, channels_pruned


class Tooltip:
    def __init__(self, widget, text, delay_ms=500, allow_disabled=False):
        self.widget = widget
        self.text = text
        self.delay_ms = delay_ms
        self.allow_disabled = allow_disabled
        self.tip_window = None
        self.after_id = None
        
        self.widget.bind("<Enter>", self.schedule_tip, add="+")
        self.widget.bind("<Leave>", self.hide_tip, add="+")
        self.widget.bind("<ButtonPress>", self.hide_tip, add="+")

        if self.allow_disabled:
            try:
                top = self.widget.winfo_toplevel()
                top.bind("<Motion>", self._on_global_motion, add="+")
                top.bind("<Leave>", self.hide_tip, add="+")
            except Exception:
                pass

    def _on_global_motion(self, event=None):
        if not self.text:
            self.hide_tip()
            return
        if not self.widget.winfo_exists():
            return
        try:
            if not self.widget.winfo_ismapped():
                self.hide_tip()
                return
            if str(self.widget.cget("state")).lower() == "disabled":
                x, y = event.x_root, event.y_root
                if self.widget.winfo_containing(x, y) == self.widget:
                    if not self.tip_window and not self.after_id:
                        self.schedule_tip()
                else:
                    self.hide_tip()
        except Exception:
            pass

    def schedule_tip(self, event=None):
        if not self.text:
            return
        self.cancel_scheduled()
        self.after_id = self.widget.after(self.delay_ms, self.show_tip)

    def cancel_scheduled(self):
        if self.after_id:
            try:
                self.widget.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None

    def show_tip(self):
        if self.tip_window or not self.text:
            return
        try:
            if not self.widget.winfo_exists():
                return
                
            x = self.widget.winfo_pointerx() + 10
            y = self.widget.winfo_pointery() + 15
            
            self.tip_window = tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.attributes("-topmost", True)
            
            border_frame = tk.Frame(tw, bg="#767676", padx=1, pady=1)
            border_frame.pack()
            
            label = tk.Label(
                border_frame,
                text=self.text,
                justify=tk.LEFT,
                bg="#fbfbfb",
                fg="#1f1f1f",
                relief=tk.FLAT,
                padx=7,
                pady=4,
                font=("Segoe UI", 9),
                wraplength=270
            )
            label.pack()
            
            tw.update_idletasks()
            w = tw.winfo_reqwidth()
            h = tw.winfo_reqheight()
            sw = tw.winfo_screenwidth()
            sh = tw.winfo_screenheight()
            if x + w > sw - 8:
                x = sw - w - 8
            if y + h > sh - 8:
                y = self.widget.winfo_pointery() - h - 6
            tw.wm_geometry(f"+{x}+{y}")
        except Exception:
            pass

    def hide_tip(self, event=None):
        self.cancel_scheduled()
        if self.tip_window:
            try:
                self.tip_window.destroy()
            except Exception:
                pass
            self.tip_window = None


def png_size(data):
    if data and len(data) >= 24 and data.startswith(b"\x89PNG\r\n\x1a\n"):
        return struct.unpack(">II", data[16:24])
    return None


def texture_image_size(texture, base_path):
    for rel in (texture.get("relative_path"), texture.get("path")):
        if isinstance(rel, str) and rel:
            path = rel if os.path.isabs(rel) else os.path.join(base_path, rel)
            try:
                with open(path, "rb") as f:
                    size = png_size(f.read(24))
                if size:
                    return size
            except OSError:
                pass
    src = texture.get("source")
    if isinstance(src, str) and src.startswith("data:image/png;base64,"):
        try:
            return png_size(base64.b64decode(src.split(",", 1)[1][:44]))
        except ValueError:
            pass
    return None


def scale_face_uvs(face, sx, sy):
    uv = face.get("uv")
    if isinstance(uv, list) and len(uv) == 4:
        face["uv"] = [round(uv[0] * sx, 4), round(uv[1] * sy, 4), round(uv[2] * sx, 4), round(uv[3] * sy, 4)]
    elif isinstance(uv, dict):
        face["uv"] = {k: [round(p[0] * sx, 4), round(p[1] * sy, 4)] for k, p in uv.items()}


def clean_textures(model, base_path, was_bedrock):
    res = model.get("resolution") or {}
    res_w, res_h = res.get("width") or 16, res.get("height") or 16
    changed = False

    def put(tex, key, val):
        nonlocal changed
        if tex.get(key) != val:
            tex[key] = val
            changed = True

    kept, remap, scale, by_name = [], {}, {}, {}
    for i, tex in enumerate(model["textures"]):
        if not isinstance(tex, dict):
            remap[i] = len(kept)
            kept.append(tex)
            continue
        size = texture_image_size(tex, base_path)
        if size:
            put(tex, "width", size[0])
            put(tex, "height", size[1])
        if was_bedrock or not tex.get("uv_width") or not tex.get("uv_height"):
            put(tex, "uv_width", res_w)
            put(tex, "uv_height", res_h)

        name = str(tex.get("name", "")).strip().lower()
        if name.endswith(".png"):
            name = name[:-4]
        if name and name in by_name:
            j = by_name[name]
            remap[i] = j
            first = kept[j]
            sx, sy = first["uv_width"] / tex["uv_width"], first["uv_height"] / tex["uv_height"]
            if (sx, sy) != (1, 1):
                scale[i] = (sx, sy)
            changed = True
        else:
            remap[i] = len(kept)
            if name:
                by_name[name] = len(kept)
            kept.append(tex)

    if len(kept) < len(model["textures"]):
        model["textures"] = kept
        for el in model.get("elements", []):
            faces = el.get("faces") if isinstance(el, dict) else None
            if not isinstance(faces, dict):
                continue
            for face in faces.values():
                t = face.get("texture") if isinstance(face, dict) else None
                if isinstance(t, int) and not isinstance(t, bool) and t in remap:
                    if t in scale:
                        scale_face_uvs(face, *scale[t])
                    face["texture"] = remap[t]
    return changed

BACKUP_DIR = "Backups"
BACKUP_KEEP = 5
BACKUP_EXT = ".bbmodel.gz"

def list_backups(base_path, model_file=None):
    d = os.path.join(base_path, BACKUP_DIR)
    out = []
    if not os.path.isdir(d):
        return out
    for f in os.listdir(d):
        m = re.match(r'^(.+)__(\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2})(?:_(\d+))?' + re.escape(BACKUP_EXT) + '$', f)
        if not m:
            continue
        name = m.group(1) + ".bbmodel"
        if model_file and name != model_file:
            continue
        try:
            when = datetime.datetime.strptime(m.group(2), "%Y-%m-%d_%H-%M-%S")
        except ValueError:
            continue
        out.append((os.path.join(d, f), name, when, int(m.group(3) or 0)))
    out.sort(key=lambda b: (b[2], b[3]), reverse=True)
    return [b[:3] for b in out]


def backup_model(base_path, model_file, text):
    d = os.path.join(base_path, BACKUP_DIR)
    os.makedirs(d, exist_ok=True)
    stem = model_file.rsplit(".bbmodel", 1)[0]
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    taken = [re.match(re.escape(f"{stem}__{stamp}") + r'(?:_(\d+))?' + re.escape(BACKUP_EXT) + '$', f) for f in os.listdir(d)]
    taken = [int(t.group(1) or 0) for t in taken if t]
    n = max(taken) + 1 if taken else 0
    path = os.path.join(d, f"{stem}__{stamp}{f'_{n}' if n else ''}{BACKUP_EXT}")
    with gzip.open(path, "wt", encoding="utf-8") as f:
        f.write(text)
    for old_path, _, _ in list_backups(base_path, model_file)[BACKUP_KEEP:]:
        try:
            os.remove(old_path)
        except OSError:
            pass
    return path


def restore_backup(base_path, backup_path, model_file):
    with gzip.open(backup_path, "rt", encoding="utf-8") as f:
        text = f.read()
    json.loads(text)
    model_path = os.path.join(base_path, model_file)
    with open(model_path, "w", encoding="utf-8") as f:
        f.write(text)

BAKE_PRESETS = {
    "Quality": (6, "Smoothest curves, biggest file. Best for slow, wide motions."),
    "Balanced": (4, "A good middle ground for most Pokémon."),
    "Lightweight": (2, "Smallest file. Fast wiggles can look a bit stiff."),
}


MIN_WINDOW_W, MIN_WINDOW_H = 260, 200


class ScrollFrame:
    def __init__(self, parent, padx=0, pady=0):
        self.outer = tk.Frame(parent)
        self.canvas = tk.Canvas(self.outer, highlightthickness=0, bd=0, yscrollincrement=20, xscrollincrement=20)
        self.vbar = tk.Scrollbar(self.outer, orient=tk.VERTICAL, command=self.canvas.yview)
        self.hbar = tk.Scrollbar(self.outer, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.outer.grid_rowconfigure(0, weight=1)
        self.outer.grid_columnconfigure(0, weight=1)
        self.inner = tk.Frame(self.canvas, padx=padx, pady=pady)
        self.window = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.bars = (False, False)
        self.size = None
        self.inner.bind("<Configure>", self.layout)
        self.outer.bind("<Configure>", self.layout)
        top = parent.winfo_toplevel()
        top.bind("<MouseWheel>", self.on_wheel, add="+")
        top.bind("<Shift-MouseWheel>", lambda e: self.on_wheel(e, horizontal=True), add="+")
        top.bind("<Button-4>", lambda e: self.scroll(-1), add="+")
        top.bind("<Button-5>", lambda e: self.scroll(1), add="+")

    def layout(self, event=None):
        rw, rh = self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()
        ow, oh = self.outer.winfo_width(), self.outer.winfo_height()
        if ow <= 1 or oh <= 1:
            return
        sb_w, sb_h = self.vbar.winfo_reqwidth(), self.hbar.winfo_reqheight()
        need_v = rh > oh
        need_h = rw > ow - (sb_w if need_v else 0)
        if need_h and not need_v:
            need_v = rh > oh - sb_h
        if (need_v, need_h) != self.bars:
            self.bars = (need_v, need_h)
            if need_v:
                self.vbar.grid(row=0, column=1, sticky="ns")
            else:
                self.vbar.grid_remove()
            if need_h:
                self.hbar.grid(row=1, column=0, sticky="ew")
            else:
                self.hbar.grid_remove()
        cw = ow - (sb_w if need_v else 0)
        ch = oh - (sb_h if need_h else 0)
        size = (max(rw, cw), max(rh, ch))
        if size != self.size:
            self.size = size
            self.canvas.itemconfigure(self.window, width=size[0], height=size[1])
            self.canvas.configure(scrollregion=(0, 0, size[0], size[1]))

    def owns(self, widget):
        try:
            return str(widget).startswith(str(self.outer))
        except Exception:
            return False

    def scroll(self, units, horizontal=False):
        need_v, need_h = self.bars
        if horizontal and need_h:
            self.canvas.xview_scroll(units, "units")
        elif not horizontal and need_v:
            self.canvas.yview_scroll(units, "units")

    def on_wheel(self, event, horizontal=False):
        if not self.owns(event.widget) or event.widget.winfo_class() in ("Text", "TCombobox", "Listbox"):
            return
        step = event.delta / 120 if abs(event.delta) >= 120 else (1 if event.delta > 0 else -1)
        self.scroll(-int(step) or (-1 if event.delta > 0 else 1), horizontal)

    def fit(self, max_w, max_h):
        self.inner.update_idletasks()
        self.canvas.configure(width=min(self.inner.winfo_reqwidth(), max_w), height=min(self.inner.winfo_reqheight(), max_h))


class AvatarBuilderApp:
    def __init__(self, root, base_path=None):
        self.root = root
        self.root.title("Cobblemon Avatar Setup v1.3")
        self.root.minsize(MIN_WINDOW_W, MIN_WINDOW_H)
        
        # cute little icon
        if base_path:
            self.base_path = os.path.abspath(base_path)
            self.icon_path = os.path.join(self.base_path, "icon.ico")
        elif getattr(sys, 'frozen', False):
            self.base_path = os.path.dirname(sys.executable)
            self.icon_path = os.path.join(sys._MEIPASS, "icon.ico")
        else:
            self.base_path = os.path.dirname(os.path.realpath(__file__))
            self.icon_path = os.path.join(self.base_path, "icon.ico")
            
        # linux/macos users hate cute little icons
        if sys.platform == 'win32' and os.path.exists(self.icon_path):
            self.root.iconbitmap(default=self.icon_path)
            
        self.avatar_name_var = tk.StringVar(value="")
        self.icon_color_var = tk.StringVar(value="#ffffff")
        self.player_icon_var = tk.StringVar(value="")

        self.scale_var = tk.StringVar(value="1")
        self.camheight_var = tk.StringVar(value="1")
        self.nameplatepivot_var = tk.StringVar(value="1")
        self.pdollscale_var = tk.StringVar(value="1")
        self.speedscale_var = tk.BooleanVar(value=False)
        self.movespeed_var = tk.StringVar(value="0.35")
        self.customcry_var = tk.BooleanVar(value=False)
        self.cryfile_var = tk.StringVar(value="")
        self.crosshair_var = tk.BooleanVar(value=True)
        self.extra_anims_var = tk.BooleanVar(value=False)
        self.bake_math_var = tk.BooleanVar(value=False)
        self.bake_quality_var = tk.StringVar(value="Quality")
        self.bake_interp_var = tk.StringVar(value="Smooth")
        self.anim_textures_data = []
        self.quirks_data = []
        self.status_timer = None

        self.fixes_vars = {
            "fix_math_expr": tk.BooleanVar(value=True),
            "optimize_math_expr": tk.BooleanVar(value=True),
            "sound_instruction_keyframes": tk.BooleanVar(value=True),
            "auto_loop_anims": tk.BooleanVar(value=True),
            "strip_anim_prefix": tk.BooleanVar(value=True),
            "convert_generic": tk.BooleanVar(value=True),
            "reserved_names": tk.BooleanVar(value=True),
            "mesh_conflicts": tk.BooleanVar(value=True),
            "prune_empty": tk.BooleanVar(value=True),
            "base_texture_mapping": tk.BooleanVar(value=True),
            "clean_dedup_textures": tk.BooleanVar(value=True),
            "emissive_name": tk.BooleanVar(value=True),
        }
        
        def is_valid_avatar_dir(path):
            return os.path.exists(os.path.join(path, "avatar.json")) and os.path.exists(os.path.join(path, "config.lua"))

        if not is_valid_avatar_dir(self.base_path):
            if not self.choose_avatar_dir(is_valid_avatar_dir):
                self.root.destroy()
                return

        self.setup_ui()
        self.load_posers()
        self.refresh_models()
        
    def on_desc_modified(self, event=None):
        if not hasattr(self, 'desc_text'):
            return
        if self.desc_text.edit_modified():
            self.desc_text.edit_modified(False)
        content = self.desc_text.get("1.0", tk.END).rstrip("\r\n")
        lines = content.count("\n") + 1
        new_height = max(2, min(lines, 8))
        curr_height = int(self.desc_text.cget("height"))
        if new_height != curr_height:
            self.desc_text.config(height=new_height)
            self.update_window_minsize()

    def find_all_portrait_bbmodels(self):
        found = []
        for sub in ("Extra", "extra"):
            extra_dir = os.path.join(self.base_path, sub)
            if os.path.isdir(extra_dir):
                for f in os.listdir(extra_dir):
                    if f.lower() == "portrait.bbmodel":
                        p = os.path.join(extra_dir, f)
                        if p not in found:
                            found.append(p)
        if os.path.isdir(self.base_path):
            for f in os.listdir(self.base_path):
                if f.lower() == "portrait.bbmodel":
                    p = os.path.join(self.base_path, f)
                    if p not in found:
                        found.append(p)
        return found

    def find_portrait_bbmodel(self):
        models = self.find_all_portrait_bbmodels()
        return models[0] if models else None

    def get_portrait_target_path(self):
        existing = self.find_portrait_bbmodel()
        if existing:
            return existing
        dest_dir = self.base_path
        for sub in ("Extra", "extra"):
            extra_dir = os.path.join(self.base_path, sub)
            if os.path.isdir(extra_dir):
                dest_dir = extra_dir
                break
        return os.path.join(dest_dir, "PORTRAIT.bbmodel")

    def update_portrait_ui_state(self):
        if hasattr(self, 'player_icon_label'):
            self.player_icon_label.config(state="normal")
        if hasattr(self, 'player_icon_btn'):
            self.player_icon_btn.config(state="normal")

    def update_animated_textures_ui_state(self):
        config_path = os.path.join(self.base_path, "config.lua") if getattr(self, "base_path", None) else ""
        has_animated_parts = False
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    content = f.read()
                if re.search(r'\banimatedParts\b', content):
                    has_animated_parts = True
            except Exception:
                pass

        if hasattr(self, 'btn_anim_tex'):
            if has_animated_parts:
                self.btn_anim_tex.config(state="normal")
                if hasattr(self, 'anim_tex_tooltip'):
                    self.anim_tex_tooltip.text = ""
                    self.anim_tex_tooltip.hide_tip()
            else:
                self.btn_anim_tex.config(state="disabled")
                if hasattr(self, 'anim_tex_tooltip'):
                    self.anim_tex_tooltip.text = "This feature is not compatible with the old kcin2001 template."

    def create_portrait_model_data(self, avatar_png_path, portrait_path, width, height):
        portrait_dir = os.path.dirname(portrait_path)
        rel_path = os.path.relpath(avatar_png_path, portrait_dir).replace("\\", "/")

        cube_uuid = "bf32508f-56de-e263-31f1-f208d8c9f3fd"
        group_uuid = "3b48086b-35d8-3bf3-36df-d587fb492ae4"
        tex_uuid = "51567ef7-2ebd-9c75-e86e-c49e3c4b3b6c"

        return {
            "meta": {"format_version": "5.0", "model_format": "free", "box_uv": False},
            "name": "PORTRAIT",
            "model_identifier": "PORTRAIT",
            "visible_box": [1, 1, 0],
            "resolution": {"width": 16, "height": 16},
            "elements": [
                {
                    "name": "image",
                    "box_uv": False,
                    "from": [-4, 0, -1],
                    "to": [4, 8, 0],
                    "origin": [0, 0, 0],
                    "faces": {
                        "north": {"uv": [0, 0, width, height], "texture": 0},
                        "east": {"uv": [0, 0, 0, 0], "texture": None},
                        "south": {"uv": [0, 0, 0, 0], "texture": None},
                        "west": {"uv": [0, 0, 0, 0], "texture": None},
                        "up": {"uv": [0, 0, 0, 0], "texture": None},
                        "down": {"uv": [0, 0, 0, 0], "texture": None}
                    },
                    "type": "cube",
                    "uuid": cube_uuid
                }
            ],
            "groups": [
                {
                    "name": "PORTRAIT",
                    "origin": [0, 0, 0],
                    "rotation": [0, 0, 0],
                    "color": 0,
                    "uuid": group_uuid,
                    "export": True,
                    "isOpen": True,
                    "visibility": True
                }
            ],
            "outliner": [
                {
                    "uuid": group_uuid,
                    "isOpen": True,
                    "children": [cube_uuid]
                }
            ],
            "textures": [
                {
                    "name": "avatar.png",
                    "relative_path": rel_path,
                    "id": "0",
                    "width": width,
                    "height": height,
                    "uv_width": width,
                    "uv_height": height,
                    "particle": False,
                    "render_mode": "default",
                    "visible": True,
                    "internal": True,
                    "saved": True,
                    "uuid": tex_uuid,
                    "source": ""
                }
            ]
        }

    def apply_player_icon_to_portrait(self, portrait_path, avatar_png_path, width, height):
        if not os.path.exists(portrait_path):
            portrait_data = self.create_portrait_model_data(avatar_png_path, portrait_path, width, height)
        else:
            try:
                with open(portrait_path, "r", encoding="utf-8") as f:
                    portrait_data = json.load(f)
            except Exception:
                portrait_data = self.create_portrait_model_data(avatar_png_path, portrait_path, width, height)

            portrait_dir = os.path.dirname(portrait_path)
            rel_path = os.path.relpath(avatar_png_path, portrait_dir).replace("\\", "/")

            existing_textures = portrait_data.get("textures", [])
            if existing_textures and isinstance(existing_textures, list) and isinstance(existing_textures[0], dict):
                tex = existing_textures[0]
            else:
                tex = {}

            tex["name"] = "avatar.png"
            tex["relative_path"] = rel_path
            tex["folder"] = ""
            tex["namespace"] = ""
            tex["id"] = "0"
            tex["width"] = width
            tex["height"] = height
            tex["uv_width"] = width
            tex["uv_height"] = height
            tex["source"] = ""
            if "uuid" not in tex:
                tex["uuid"] = "51567ef7-2ebd-9c75-e86e-c49e3c4b3b6c"

            portrait_data["textures"] = [tex]

            elements = portrait_data.get("elements", [])
            target_cube = None
            for el in elements:
                if isinstance(el, dict) and el.get("name") == "image":
                    target_cube = el
                    break
            if not target_cube and elements and isinstance(elements[0], dict):
                target_cube = elements[0]

            if target_cube:
                faces = target_cube.setdefault("faces", {})
                north = faces.setdefault("north", {})
                north["uv"] = [0, 0, width, height]
                north["texture"] = 0

        os.makedirs(os.path.dirname(portrait_path), exist_ok=True)
        with open(portrait_path, "w", encoding="utf-8") as f:
            json.dump(portrait_data, f, separators=(',', ':'), ensure_ascii=False)

    def process_and_save_player_icon(self, selected_path, target_png_path):
        try:
            import importlib
            pil_image = importlib.import_module("PIL.Image")
            with pil_image.open(selected_path) as img:
                img = img.convert("RGBA")
                orig_w, orig_h = img.size
                max_side = max(orig_w, orig_h)
                
                if orig_w != orig_h:
                    square_img = pil_image.new("RGBA", (max_side, max_side), (0, 0, 0, 0))
                    offset = ((max_side - orig_w) // 2, (max_side - orig_h) // 2)
                    square_img.paste(img, offset)
                else:
                    square_img = img

                if max_side > 128:
                    resample = getattr(pil_image, "Resampling", pil_image).LANCZOS
                    square_img = square_img.resize((128, 128), resample)
                    final_size = 128
                else:
                    final_size = max_side

                square_img.save(target_png_path, format="PNG", optimize=True)
                return final_size, final_size
        except Exception:
            pass

        try:
            tk_src = tk.PhotoImage(file=selected_path, master=self.root)
            orig_w = tk_src.width()
            orig_h = tk_src.height()
            max_side = max(orig_w, orig_h)

            if orig_w != orig_h:
                tk_square = tk.PhotoImage(width=max_side, height=max_side, master=self.root)
                offset_x = (max_side - orig_w) // 2
                offset_y = (max_side - orig_h) // 2
                tk_square.tk.call(tk_square, "copy", tk_src, "-to", offset_x, offset_y)
            else:
                tk_square = tk_src

            if max_side > 128:
                ratio = max(1, round(max_side / 128))
                tk_down = tk_square.subsample(ratio, ratio)
                final_size = tk_down.width()
                tk_down.write(target_png_path, format="png")
            else:
                final_size = max_side
                tk_square.write(target_png_path, format="png")

            return final_size, final_size
        except Exception:
            pass

        shutil.copy2(selected_path, target_png_path)
        try:
            with open(target_png_path, "rb") as f:
                hdr = f.read(32)
            if hdr.startswith(b'\x89PNG\r\n\x1a\n'):
                pw, ph = struct.unpack(">II", hdr[16:24])
                return pw, ph
        except Exception:
            pass
        return 128, 128

    def browse_player_icon(self):
        filetypes = [
            ("Image Files", "*.png;*.jpg;*.jpeg;*.bmp;*.webp"),
            ("PNG Images", "*.png"),
            ("All Files", "*.*")
        ]
        selected_path = filedialog.askopenfilename(
            parent=self.root,
            title="Select Player Icon Image",
            filetypes=filetypes
        )
        if not selected_path:
            return

        avatar_png_path = os.path.join(self.base_path, "avatar.png")
        try:
            img_width, img_height = self.process_and_save_player_icon(selected_path, avatar_png_path)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save avatar.png:\n{str(e)}", parent=self.root)
            return

        portrait_paths = self.find_all_portrait_bbmodels()
        if not portrait_paths:
            portrait_paths = [self.get_portrait_target_path()]

        try:
            for p in portrait_paths:
                self.apply_player_icon_to_portrait(p, avatar_png_path, img_width, img_height)
            self.player_icon_var.set("avatar.png")
            self.show_status(f"Player icon updated ({img_width}x{img_height})!", "green")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save PORTRAIT.bbmodel:\n{str(e)}", parent=self.root)

    def pick_icon_color(self):
        curr = self.icon_color_var.get().strip()
        if not curr.startswith("#"):
            curr = "#ffffff"
        chosen = colorchooser.askcolor(color=curr, parent=self.root, title="Select Icon Color")
        if chosen and chosen[1]:
            hex_col = chosen[1]
            self.icon_color_var.set(hex_col)
            self.update_color_preview(hex_col)

    def on_color_text_change(self, event=None):
        val = self.icon_color_var.get().strip()
        if not val.startswith("#"):
            val = "#" + val
        if re.match(r'^#[0-9a-fA-F]{6}$', val) or re.match(r'^#[0-9a-fA-F]{3}$', val):
            self.update_color_preview(val)

    def update_color_preview(self, hex_col):
        try:
            self.color_preview_btn.config(bg=hex_col, activebackground=hex_col)
        except Exception:
            pass

    def set_all_fixes(self, val):
        for k, v in self.fixes_vars.items():
            v.set(val)

    def show_status(self, text, color="green"):
        self.status_label.config(text=text, fg=color)
        if self.status_timer:
            self.root.after_cancel(self.status_timer)
        if text:
            timeout = 5000 if color == "red" else 3000
            self.status_timer = self.root.after(timeout, lambda: self.status_label.config(text=""))

    def refresh_models(self):
        models = [f for f in os.listdir(self.base_path) if f.endswith(".bbmodel") and f.lower() != "portrait.bbmodel"]
        self.model_cb['values'] = models
        if models:
            self.model_cb.current(0)
            self.on_model_select()
        else:
            self.model_cb.set('')
            self.on_model_select()
            self.show_status("Place a .bbmodel file in this folder and click Refresh.", "red")
        self.update_portrait_ui_state()

    def on_model_select(self, event=None):
        model_file = self.model_var.get()
        if model_file:
            modelname = model_file.rsplit(".bbmodel", 1)[0]
            if re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', modelname):
                self.head_prefix_var.set(f"models.{modelname}.")
            else:
                escaped_modelname = modelname.replace("'", "\\'")
                self.head_prefix_var.set(f"models['{escaped_modelname}'].")
        else:
            self.head_prefix_var.set("models.")
        self.load_avatar_config()

    def load_avatar_config(self):
        avatar_path = os.path.join(self.base_path, "avatar.json")
        config_path = os.path.join(self.base_path, "config.lua")

        if os.path.exists(avatar_path):
            try:
                with open(avatar_path, "r", encoding="utf-8-sig") as f:
                    meta = json.load(f)

                current_name = str(meta.get("name", "")).strip()
                is_fresh_boot = current_name.lower() in ("", "blankmon")
                first_load = not getattr(self, "fix_defaults_applied", False)
                self.fix_defaults_applied = True

                if is_fresh_boot:
                    self.avatar_name_var.set("")
                    self.desc_text.delete("1.0", tk.END)
                    if first_load:
                        self.set_all_fixes(True)
                        self.bake_math_var.set(False)
                else:
                    self.avatar_name_var.set(current_name)
                    desc_val = str(meta.get("description", ""))
                    self.desc_text.delete("1.0", tk.END)
                    self.desc_text.insert("1.0", desc_val)
                    if first_load:
                        self.set_all_fixes(False)

                self.on_desc_modified()

                icon_col = str(meta.get("color", "#ffffff")).strip()
                if not icon_col.startswith("#"):
                    icon_col = "#" + icon_col
                self.icon_color_var.set(icon_col)
                self.update_color_preview(icon_col)
                
                auto_scripts = []
                for k, v in meta.items():
                    if k.lower() in ("autoscripts", "auto_scripts") and isinstance(v, list):
                        auto_scripts = [s.replace("\\", "/").strip() for s in v if isinstance(s, str)]
                        break

                self.extra_anims_var.set(any(s.lower() in ("poser/extras", "poser/extras.lua") for s in auto_scripts))
                
                for script in reversed(auto_scripts):
                    if not script or "extras" in script.lower() or "priority" in script.lower():
                        continue
                    filename = re.split(r'[/\\]', script)[-1]
                    raw = re.sub(r'[^a-z0-9]', '', re.sub(r'\.lua$', '', filename, flags=re.I).lower())
                    if not raw:
                        continue
                    
                    matched = False
                    for idx, val in enumerate(self.poser_cb['values']):
                        norm_val = re.sub(r'[^a-z0-9]', '', val.lower())
                        norm_map = re.sub(r'[^a-z0-9]', '', self.poser_mapping.get(val, "").lower())
                        if raw in (norm_val, norm_map):
                            self.poser_var.set(val)
                            self.poser_cb.set(val)
                            self.poser_cb.current(idx)
                            matched = True
                            break
                    if matched:
                        break
            except Exception:
                pass

        if os.path.exists(os.path.join(self.base_path, "avatar.png")):
            self.player_icon_var.set("avatar.png")
        else:
            self.player_icon_var.set("")
        self.update_portrait_ui_state()
        self.update_animated_textures_ui_state()

        if not os.path.exists(config_path):
            return

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                config_content = f.read()
        except Exception:
            return

        head_match = re.search(r'\["head"\]\s*=\s*([^,\n\r]+)', config_content)
        if head_match:
            head_val = head_match.group(1).strip()
            if "NAME_HERE" not in head_val and "PATH.TO.HEAD" not in head_val:
                clean_head = head_val.strip("[]\"' ")
                if clean_head.upper() in ("NONE", "NIL"):
                    self.head_var.set("")
                else:
                    prefix = self.head_prefix_var.get()
                    prefix_no_dot = prefix[:-1] if prefix.endswith(".") else prefix
                    if head_val.startswith(prefix):
                        val = head_val[len(prefix):]
                    elif head_val.startswith(prefix_no_dot):
                        val = head_val[len(prefix_no_dot):]
                    else:
                        val = re.sub(r'^models(?:\[["\'].*?["\']\]|\.[a-zA-Z0-9_-]+)\.?', '', head_val)
                    
                    if val.strip("[]\"' ").upper() in ("NONE", "NIL"):
                        self.head_var.set("")
                    else:
                        self.head_var.set(val)

        def set_str_var(var, pattern):
            m = re.search(pattern, config_content)
            if m:
                var.set(m.group(1).strip())

        def set_bool_var(var, pattern, toggle_fn=None):
            m = re.search(pattern, config_content)
            if m:
                val = m.group(1).strip().lower() == "true"
                var.set(val)
                if toggle_fn:
                    toggle_fn()

        set_str_var(self.scale_var, r'pokescale\s*=\s*([0-9.-]+)')
        set_str_var(self.camheight_var, r'camheight\s*=\s*([0-9.-]+)')
        set_str_var(self.nameplatepivot_var, r'nameplatepivot\s*=\s*([0-9.-]+)')
        set_str_var(self.pdollscale_var, r'pdollscale\s*=\s*([0-9.-]+)')
        set_str_var(self.movespeed_var, r'movespeed\s*=\s*([0-9.-]+)')

        set_bool_var(self.speedscale_var, r'speedscale\s*=\s*(true|false)', lambda: getattr(self, 'toggle_speed_fn', lambda: None)())
        set_bool_var(self.customcry_var, r'customcry\s*=\s*(true|false)', lambda: getattr(self, 'toggle_cry_fn', lambda: None)())
        set_bool_var(self.crosshair_var, r'crosshairAdjust\s*=\s*(true|false)')

        if self.customcry_var.get():
            model_file = self.model_var.get()
            if model_file:
                modelname = model_file.rsplit(".bbmodel", 1)[0]
                base_cry_name = modelname.split("_")[0]
                expected_cry = os.path.join(self.base_path, f"{base_cry_name}_cry.ogg")
                if os.path.exists(expected_cry):
                    self.cryfile_var.set(expected_cry)
                else:
                    legacy_cry = os.path.join(self.base_path, f"{modelname}_cry.ogg")
                    if os.path.exists(legacy_cry):
                        self.cryfile_var.set(legacy_cry)

        self.anim_textures_data.clear()
        if re.search(r'\banimatedParts\b', config_content):
            parts_match = re.findall(r'\{\s*part\s*=\s*([^,\n\r]+),\s*animtexname\s*=\s*["\']([^"\']+)["\'],\s*framenumber\s*=\s*([0-9]+),\s*animfps\s*=\s*([0-9.]+),\s*animemissive\s*=\s*(true|false)\s*\}', config_content)
            if parts_match:
                for p, name, fnum, fps, em in parts_match:
                    if int(fnum) > 0:
                        p_clean = p.strip()
                        self.anim_textures_data.append({
                            'part': "" if p_clean == "nil" else p_clean,
                            'animtexname': name.strip(),
                            'framenumber': int(fnum), 'animfps': float(fps),
                            'animemissive': em.lower() == 'true'
                        })
        self.update_animated_textures_ui_state()

        self.quirks_data.clear()
        for line in config_content.splitlines():
            line_str = line.strip()
            if line_str.startswith("--"):
                continue
            m = re.search(r'addquirk\s*\(([^)]+)\)', line_str)
            if not m:
                continue
            args_str = m.group(1).strip()
            args = split_lua_args(args_str)
            if len(args) >= 2:
                q_name = args[0].strip(' "\'')
                q_anim = args[1].strip()
                q_min = 8.0
                q_max = 30.0
                q_pose = ""
                
                if len(args) >= 3 and args[2].strip():
                    try:
                        q_min = float(args[2].strip())
                    except ValueError:
                        pass
                if len(args) >= 4 and args[3].strip():
                    try:
                        q_max = float(args[3].strip())
                    except ValueError:
                        pass
                if len(args) >= 5 and args[4].strip():
                    raw_pose = args[4].strip()
                    if raw_pose != "nil":
                        q_pose = raw_pose
                    
                self.quirks_data.append({
                    'name': q_name,
                    'anim': q_anim,
                    'min': q_min,
                    'max': q_max,
                    'pose': q_pose
                })

    def get_available_animation_names(self):
        model_file = self.model_var.get()
        if not model_file:
            return []
        model_path = os.path.join(self.base_path, model_file)
        if not os.path.exists(model_path):
            return []
        try:
            with open(model_path, "r", encoding="utf-8") as f:
                model_text = f.read()
            model_text = re.sub(r'-?\bNaN\b', "0", model_text)
            model_data = json.loads(model_text)
            anims = []
            for a in model_data.get("animations", []):
                if isinstance(a, dict) and "name" in a:
                    raw_n = a["name"]
                    clean_n = re.sub(r'^animations?\.[^.]+\.', '', raw_n)
                    if clean_n not in anims:
                        anims.append(clean_n)
            return sorted(anims)
        except Exception:
            return []

    def auto_detect_poser(self):
        model_file = self.model_var.get()
        if not model_file:
            self.show_status("Error: Please select a .bbmodel file first.", "red")
            return

        model_path = os.path.join(self.base_path, model_file)
        try:
            with open(model_path, "r", encoding="utf-8") as f:
                model_text = f.read()
        except Exception as e:
            self.show_status(f"Error: Failed to read .bbmodel: {str(e)}", "red")
            return
            
        prefix = r'(?:animations?\.[^.\"]+\.)?'
        has_ground = bool(re.search(rf'"name"\s*:\s*"{prefix}(?:ground_idle|ground_walk|ground_run)"', model_text))
        has_water = bool(re.search(rf'"name"\s*:\s*"{prefix}(?:water_idle|water_swim)"', model_text))
        has_surface = bool(re.search(rf'"name"\s*:\s*"{prefix}(?:surfacewater_idle|surfacewater_swim)"', model_text))
        has_air = bool(re.search(rf'"name"\s*:\s*"{prefix}(?:air_idle|air_fly)"', model_text))
        
        # Automatic poser checks, I think the logic is right?
        poser_key = "standard"
        if has_ground and has_air and (has_water or has_surface):
            poser_key = "complete"
        elif has_water and has_surface:
            poser_key = "water"
        elif has_air and not has_water and not has_surface:
            poser_key = "flying"
        elif has_water and not has_surface:
            poser_key = "water_no_surface"
        elif has_surface and not has_water:
            poser_key = "water_only_surface"
            
        target_display_name = next(
            (display for display, raw in self.poser_mapping.items() if raw.lower() == poser_key), 
            None
        )
        
        if target_display_name and target_display_name in self.poser_cb['values']:
            self.poser_var.set(target_display_name)
            self.show_status(f"Poser '{target_display_name}' detected!", "green")
        else:
            standard_key = next((name for name in self.poser_cb['values'] if name.lower() == "standard"), None)
            if standard_key:
                self.poser_var.set(standard_key)
                self.show_status("Defaulted to standard Poser.", "green")

    def auto_find_head_path(self):
        try:
            model_file = self.model_var.get()
            if not model_file:
                self.show_status("Error: Please select a .bbmodel file first.", "red")
                return

            target_input = self.head_var.get().strip()
            clean_target = target_input.strip("[]\"' ")
            original_target = target_input if (clean_target and clean_target.upper() != "NONE") else "head"

            display_target = original_target
            if display_target.endswith("]"):
                match = re.search(r"\[['\"]([^'\"]+)['\"]\]$", display_target)
                if match:
                    display_target = match.group(1)
            elif "." in display_target:
                display_target = display_target.split(".")[-1]

            model_path = os.path.join(self.base_path, model_file)
            with open(model_path, "r", encoding="utf-8") as f:
                model_text = f.read()
            model_text = re.sub(r'-?\bNaN\b', "0", model_text)
            model_data = json.loads(model_text)
            
            uuid_to_name = {}
            for group in model_data.get("groups", []):
                if "uuid" in group and "name" in group:
                    uuid_to_name[group["uuid"]] = group["name"]
            
            outliner = model_data.get("outliner", [])
            
            def search_outliner(nodes, current_path, search_target):
                for node in nodes:
                    if isinstance(node, dict):
                        name = node.get("name", "")
                        if not name and "uuid" in node:
                            name = uuid_to_name.get(node["uuid"], "")
                            
                        name = str(name)
                        new_path = current_path + [name]
                        if name.strip().lower() == search_target.strip().lower():
                            return new_path
                        
                        children = node.get("children", [])
                        if isinstance(children, list) and children:
                            result = search_outliner(children, new_path, search_target)
                            if result:
                                return result
                return None
                
            found_path = global_search_outliner(uuid_to_name, outliner, [], original_target)
            
            if not found_path and display_target != original_target:
                found_path = global_search_outliner(uuid_to_name, outliner, [], display_target)
            
            if found_path:
                formatted_suffix = ""
                for p in found_path:
                    if re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', p):
                        if formatted_suffix:
                            formatted_suffix += f".{p}"
                        else:
                            formatted_suffix = p
                    else:
                        formatted_suffix += f"['{p}']"
                        
                self.head_var.set(formatted_suffix)
                self.show_status(f"Head group '{found_path[-1]}' detected!", "green")
            else:
                self.show_status(f"Could not find any group named '{display_target}'.", "red")
                
        except Exception as e:
            self.show_status(f"Error: Failed to run Auto Find: {str(e)}", "red")

    def load_posers(self):
        # Unnecessary, but I wanted it to match the order of the original script
        display_names = []
        self.poser_mapping = {}
        poser_dir = os.path.join(self.base_path, "Poser")
        if os.path.exists(poser_dir):
            for file in os.listdir(poser_dir):
                if file.endswith(".lua") and not (file.startswith("priority") or file.startswith("Extras")):
                    raw_name = file.rsplit(".", 1)[0]
                    
                    if raw_name.lower() == "water_no_surface":
                        display_name = "Water (No surface)"
                    elif raw_name.lower() == "water_only_surface":
                        display_name = "Water (Only surface)"
                    else:
                        display_name = raw_name
                        
                    display_names.append(display_name)
                    self.poser_mapping[display_name] = raw_name
        
        preferred_order = [
            "standard",
            "water",
            "water (no surface)",
            "water (only surface)",
            "flying",
            "complete"
        ]
        display_names.sort(key=lambda x: preferred_order.index(x.lower()) if x.lower() in preferred_order else 999)
        
        self.poser_cb['values'] = display_names
        standard_key = next((name for name in display_names if name.lower() == "standard"), None)
        if standard_key:
            self.poser_var.set(standard_key)
        elif display_names:
            self.poser_cb.current(0)

    def open_animated_textures_dialog(self):
        if hasattr(self, "btn_anim_tex") and str(self.btn_anim_tex.cget("state")).lower() == "disabled":
            messagebox.showinfo("Incompatible Template", "This feature is not compatible with the old template.", parent=self.root)
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("Configure Animated Textures")
        dlg.grab_set()
        dlg.geometry("500x420")
        dlg.minsize(500, 420)
        dlg.config(padx=15, pady=15)

        tk.Label(dlg, text="Animated Textures Configuration", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 10))

        def get_short_part_name(path):
            if not path or path == "nil":
                return ""
            if path.endswith("]"):
                m = re.search(r"\[['\"]([^'\"]+)['\"]\]$", path)
                if m:
                    return m.group(1)
            if "." in path:
                return path.split(".")[-1]
            return path

        list_frame = tk.Frame(dlg)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        columns = ("part", "name", "frames", "fps", "emissive")
        tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=8)
        tree.heading("part", text="Model Part Path")
        tree.heading("name", text="Texture Name")
        tree.heading("frames", text="Frames")
        tree.heading("fps", text="FPS")
        tree.heading("emissive", text="Emissive")
        
        tree.column("part", width=110)
        tree.column("name", width=150)
        tree.column("frames", width=55, anchor="center")
        tree.column("fps", width=55, anchor="center")
        tree.column("emissive", width=65, anchor="center")
        
        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        def refresh_list():
            for row in tree.get_children():
                tree.delete(row)
            for item in self.anim_textures_data:
                short_part = get_short_part_name(item.get('part', ''))
                tree.insert("", tk.END, values=(
                    short_part, item.get('animtexname', ''),
                    item.get('framenumber', 0), item.get('animfps', 10),
                    "Yes" if item.get('animemissive') else "No"
                ))

        refresh_list()

        btn_frame = tk.Frame(dlg)
        btn_frame.pack(fill=tk.X, pady=10)

        def edit_part(index=None):
            is_new = index is None
            item = self.anim_textures_data[index] if not is_new else {'part': '', 'animtexname': '', 'framenumber': 4, 'animfps': 10.0, 'animemissive': False}
            
            edit_win = tk.Toplevel(dlg)
            edit_win.title("Add Part" if is_new else "Edit Part")
            edit_win.grab_set()
            edit_win.config(padx=15, pady=15)
            edit_win.minsize(480, 240)
            
            lbl_part = tk.Label(edit_win, text="Model Part Path:")
            lbl_part.grid(row=0, column=0, sticky="e", pady=5)
            part_frame = tk.Frame(edit_win)
            part_frame.grid(row=0, column=1, sticky="w", pady=5)
            part_var = tk.StringVar(value=item['part'])
            part_entry = tk.Entry(part_frame, textvariable=part_var, width=35)
            part_entry.pack(side=tk.LEFT, padx=(0, 5))
            tip_part = "Hierarchy path to the model bone or group to animate (e.g. models.ponyta.tail)."
            Tooltip(lbl_part, tip_part)

            def auto_find_part():
                target_input = part_var.get().strip()
                if not target_input:
                    messagebox.showerror("Error", "Please type the name of the group that should be animated first.", parent=edit_win)
                    return
                
                model_file = self.model_var.get()
                if not model_file:
                    messagebox.showerror("Error", "Please select a .bbmodel file on the main window first.", parent=edit_win)
                    return
                try:
                    display_target = target_input
                    if display_target.endswith("]"):
                        m = re.search(r"\[['\"]([^'\"]+)['\"]\]$", display_target)
                        if m:
                            display_target = m.group(1)
                    elif "." in display_target:
                        display_target = display_target.split(".")[-1]
                        
                    model_path = os.path.join(self.base_path, model_file)
                    with open(model_path, "r", encoding="utf-8") as f:
                        model_text = f.read()
                    model_text = re.sub(r'-?\bNaN\b', "0", model_text)
                    model_data = json.loads(model_text)
                    
                    uuid_to_name = {}
                    for group in model_data.get("groups", []):
                        if "uuid" in group and "name" in group:
                            uuid_to_name[group["uuid"]] = group["name"]
                    
                    outliner = model_data.get("outliner", [])
                    found_path = global_search_outliner(uuid_to_name, outliner, [], display_target)
                    if not found_path and display_target != target_input:
                        found_path = global_search_outliner(uuid_to_name, outliner, [], target_input)
                        
                    if found_path:
                        prefix = self.head_prefix_var.get() if hasattr(self, 'head_prefix_var') and self.head_prefix_var.get() else "models."
                        if not prefix:
                            m_name = os.path.splitext(model_file)[0]
                            prefix = f"models.{m_name}." if re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', m_name) else f"models['{m_name}']."
                            
                        formatted_suffix = ""
                        for p in found_path:
                            if re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', p):
                                if formatted_suffix:
                                    formatted_suffix += f".{p}"
                                else:
                                    formatted_suffix = p
                            else:
                                formatted_suffix += f"['{p}']"
                                
                        if formatted_suffix.startswith("[") and prefix.endswith("."):
                            full_path = f"{prefix[:-1]}{formatted_suffix}"
                        else:
                            full_path = f"{prefix}{formatted_suffix}"
                        part_var.set(full_path)
                    else:
                        messagebox.showerror("Not Found", f"Could not find any group named '{display_target}' in the .bbmodel.", parent=edit_win)
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to search .bbmodel: {str(e)}", parent=edit_win)

            btn_auto_part = tk.Button(part_frame, text="Auto", command=auto_find_part, width=6)
            btn_auto_part.pack(side=tk.LEFT)

            lbl_tex_name = tk.Label(edit_win, text="Texture Base Name:")
            lbl_tex_name.grid(row=1, column=0, sticky="e", pady=5)
            name_var = tk.StringVar(value=item['animtexname'])
            name_entry = tk.Entry(edit_win, textvariable=name_var, width=25)
            name_entry.grid(row=1, column=1, sticky="w", pady=5)
            tip_tex_name = "Prefix name of the animation frame image files without numbers (e.g. 'flame_' for flame_0.png, flame_1.png)."
            Tooltip(lbl_tex_name, tip_tex_name)

            lbl_frames = tk.Label(edit_win, text="Frame Count:")
            lbl_frames.grid(row=2, column=0, sticky="e", pady=5)
            frame_var = tk.StringVar(value=str(item['framenumber']))
            frame_entry = tk.Entry(edit_win, textvariable=frame_var, width=10)
            frame_entry.grid(row=2, column=1, sticky="w", pady=5)
            tip_frames = "Total number of sequential texture frames in the animation sequence."
            Tooltip(lbl_frames, tip_frames)

            lbl_fps = tk.Label(edit_win, text="Animation FPS:")
            lbl_fps.grid(row=3, column=0, sticky="e", pady=5)
            fps_var = tk.StringVar(value=str(item['animfps']))
            fps_entry = tk.Entry(edit_win, textvariable=fps_var, width=10)
            fps_entry.grid(row=3, column=1, sticky="w", pady=5)
            tip_fps = "Playback speed in frames per second for the texture animation cycle."
            Tooltip(lbl_fps, tip_fps)

            lbl_em = tk.Label(edit_win, text="Emissive Texture:")
            lbl_em.grid(row=4, column=0, sticky="e", pady=5)
            em_var = tk.BooleanVar(value=item['animemissive'])
            em_cb = tk.Checkbutton(edit_win, variable=em_var)
            em_cb.grid(row=4, column=1, sticky="w", pady=5)
            tip_em = "When enabled, renders the texture as an emissive/glow layer that stays bright in the dark."
            Tooltip(lbl_em, tip_em)

            def save_part():
                try:
                    new_item = {
                        'part': part_var.get().strip(),
                        'animtexname': name_var.get().strip(),
                        'framenumber': int(frame_var.get()),
                        'animfps': float(fps_var.get()),
                        'animemissive': em_var.get()
                    }
                    if is_new:
                        self.anim_textures_data.append(new_item)
                    else:
                        self.anim_textures_data[index] = new_item
                    edit_win.destroy()
                    refresh_list()
                except ValueError:
                    messagebox.showerror("Invalid Input", "Frame Count and FPS must be valid numbers.", parent=edit_win)

            btn_save_part = tk.Button(edit_win, text="Save", command=save_part, width=15)
            btn_save_part.grid(row=5, column=0, columnspan=2, pady=(15, 0))

        def on_add():
            edit_part()

        def on_edit():
            sel = tree.selection()
            if not sel:
                return
            idx = tree.index(sel[0])
            edit_part(idx)

        def on_clone():
            sel = tree.selection()
            if not sel:
                return
            idx = tree.index(sel[0])
            cloned = dict(self.anim_textures_data[idx])
            self.anim_textures_data.append(cloned)
            refresh_list()

        def on_del():
            sel = tree.selection()
            if not sel:
                return
            idx = tree.index(sel[0])
            del self.anim_textures_data[idx]
            refresh_list()

        def on_clear():
            if not self.anim_textures_data:
                return
            if messagebox.askyesno("Clear All", "Are you sure you want to clear all animated textures?", parent=dlg):
                self.anim_textures_data.clear()
                refresh_list()

        btn_add_part = tk.Button(btn_frame, text="Add Part...", command=on_add, width=12)
        btn_add_part.pack(side=tk.LEFT, padx=2)
        btn_edit_part = tk.Button(btn_frame, text="Edit Part...", command=on_edit, width=12)
        btn_edit_part.pack(side=tk.LEFT, padx=2)
        btn_clone_part = tk.Button(btn_frame, text="Clone Part", command=on_clone, width=12)
        btn_clone_part.pack(side=tk.LEFT, padx=2)
        btn_del_part = tk.Button(btn_frame, text="Delete", command=on_del, width=10)
        btn_del_part.pack(side=tk.LEFT, padx=2)
        btn_clear_part = tk.Button(btn_frame, text="Clear All", command=on_clear, width=10)
        btn_clear_part.pack(side=tk.LEFT, padx=2)

        menu_blank = tk.Menu(dlg, tearoff=0)
        menu_blank.add_command(label="Add new part", command=on_add)
        menu_blank.add_command(label="Clear", command=on_clear)

        menu_item = tk.Menu(dlg, tearoff=0)
        menu_item.add_command(label="Edit part", command=on_edit)
        menu_item.add_command(label="Clone part", command=on_clone)
        menu_item.add_command(label="Delete part", command=on_del)

        def on_tree_right_click(event):
            item = tree.identify_row(event.y)
            if item:
                tree.selection_set(item)
                menu_item.post(event.x_root, event.y_root)
            else:
                menu_blank.post(event.x_root, event.y_root)

        tree.bind("<Button-3>", on_tree_right_click)
        tree.bind("<Button-2>", on_tree_right_click)
        tree.bind("<Double-1>", lambda e: on_edit() if tree.selection() else None)

        btn_save_close_anim = tk.Button(dlg, text="Save & Close", command=dlg.destroy, width=15)
        btn_save_close_anim.pack(side=tk.BOTTOM, pady=(10, 0))

    def open_quirks_dialog(self):
        dlg = tk.Toplevel(self.root)
        dlg.title("Configure Quirks")
        dlg.grab_set()
        dlg.geometry("580x420")
        dlg.minsize(560, 420)
        dlg.config(padx=15, pady=15)

        tk.Label(dlg, text="Quirks Configuration", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 10))

        list_frame = tk.Frame(dlg)
        list_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        columns = ("name", "anim", "min", "max", "pose")
        tree = ttk.Treeview(list_frame, columns=columns, show="headings", height=8)
        tree.heading("name", text="Quirk Name")
        tree.heading("anim", text="Animation")
        tree.heading("min", text="Min (s)")
        tree.heading("max", text="Max (s)")
        tree.heading("pose", text="Base Animation")
        
        tree.column("name", width=110)
        tree.column("anim", width=125)
        tree.column("min", width=65, anchor="center")
        tree.column("max", width=65, anchor="center")
        tree.column("pose", width=125)
        
        scroll = ttk.Scrollbar(list_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

        def refresh_list():
            for row in tree.get_children():
                tree.delete(row)
            for item in self.quirks_data:
                q_name = item.get('name', '')
                raw_anim = item.get('anim', '')
                anim_disp = extract_anim_name(raw_anim) or q_name
                raw_pose = item.get('pose', '')
                pose_disp = extract_anim_name(raw_pose) if raw_pose else "-"
                tree.insert("", tk.END, values=(
                    q_name,
                    anim_disp,
                    fmt_num(item.get('min', 8.0)),
                    fmt_num(item.get('max', 30.0)),
                    pose_disp
                ))

        refresh_list()

        btn_frame = tk.Frame(dlg)
        btn_frame.pack(fill=tk.X, pady=10)

        def edit_quirk(index=None):
            is_new = index is None
            item = self.quirks_data[index] if not is_new else {
                'name': '',
                'anim': '',
                'min': 8.0,
                'max': 30.0,
                'pose': ''
            }
            
            edit_win = tk.Toplevel(dlg)
            edit_win.title("Add Quirk" if is_new else "Edit Quirk")
            edit_win.grab_set()
            edit_win.config(padx=15, pady=15)
            edit_win.minsize(420, 200)

            anim_choices = self.get_available_animation_names()
            
            lbl_name = tk.Label(edit_win, text="Quirk Name:")
            lbl_name.grid(row=0, column=0, sticky="e", pady=5)
            Tooltip(lbl_name, "Unique identifier for this quirk (e.g. 'blink', 'sleep1'). Matches Bedrock/Cobblemon quirk definitions.")
            name_var = tk.StringVar(value=item.get('name', ''))
            name_entry = tk.Entry(edit_win, textvariable=name_var, width=28)
            name_entry.grid(row=0, column=1, sticky="w", pady=5)

            lbl_anim = tk.Label(edit_win, text="Quirk Animation:")
            lbl_anim.grid(row=1, column=0, sticky="e", pady=5)
            Tooltip(lbl_anim, "The animation that plays when this quirk triggers (e.g. 'sleep_quirk'). If left blank, defaults to the Quirk Name.")
            anim_var = tk.StringVar(value=extract_anim_name(item.get('anim', '')))
            anim_cb = ttk.Combobox(edit_win, textvariable=anim_var, values=anim_choices, width=26)
            anim_cb.grid(row=1, column=1, sticky="w", pady=5)

            lbl_pose = tk.Label(edit_win, text="Base Animation:")
            lbl_pose.grid(row=2, column=0, sticky="e", pady=5)
            Tooltip(lbl_pose, "The base/pose animation that must currently be active for this quirk to trigger (e.g. 'sleep'). Leave blank to allow triggering at any time.")
            pose_var = tk.StringVar(value=extract_anim_name(item.get('pose', '')))
            pose_cb = ttk.Combobox(edit_win, textvariable=pose_var, values=anim_choices, width=26)
            pose_cb.grid(row=2, column=1, sticky="w", pady=5)

            lbl_min = tk.Label(edit_win, text="Min Interval (sec):")
            lbl_min.grid(row=3, column=0, sticky="e", pady=5)
            Tooltip(lbl_min, "Minimum cooldown time in seconds before this quirk can trigger again.")
            min_var = tk.StringVar(value=fmt_num(item.get('min', 8.0)))
            min_entry = tk.Entry(edit_win, textvariable=min_var, width=10)
            min_entry.grid(row=3, column=1, sticky="w", pady=5)

            lbl_max = tk.Label(edit_win, text="Max Interval (sec):")
            lbl_max.grid(row=4, column=0, sticky="e", pady=5)
            Tooltip(lbl_max, "Maximum wait time in seconds before this quirk triggers again.")
            max_var = tk.StringVar(value=fmt_num(item.get('max', 30.0)))
            max_entry = tk.Entry(edit_win, textvariable=max_var, width=10)
            max_entry.grid(row=4, column=1, sticky="w", pady=5)

            def save_quirk():
                n = name_var.get().strip()
                if not n:
                    messagebox.showerror("Invalid Input", "Quirk Name cannot be empty.", parent=edit_win)
                    return
                try:
                    mn = float(min_var.get())
                    mx = float(max_var.get())
                except ValueError:
                    messagebox.showerror("Invalid Input", "Min and Max intervals must be valid numbers.", parent=edit_win)
                    return
                
                if is_new:
                    existing = [q['name'] for q in self.quirks_data]
                else:
                    existing = [q['name'] for i, q in enumerate(self.quirks_data) if i != index]
                n = get_unique_quirk_name(n, existing)
                
                raw_anim = anim_var.get().strip()
                anim_saved = format_anim_ref(raw_anim) if raw_anim else format_anim_ref(n)
                
                raw_pose = pose_var.get().strip()
                pose_saved = format_anim_ref(raw_pose) if raw_pose else ""
                
                new_item = {
                    'name': n,
                    'anim': anim_saved,
                    'min': mn,
                    'max': mx,
                    'pose': pose_saved
                }
                if is_new:
                    self.quirks_data.append(new_item)
                else:
                    self.quirks_data[index] = new_item
                edit_win.destroy()
                refresh_list()

            btn_save_quirk = tk.Button(edit_win, text="Save", command=save_quirk, width=15)
            btn_save_quirk.grid(row=6, column=0, columnspan=2, pady=(15, 0))

        def on_add():
            edit_quirk()

        def on_edit():
            sel = tree.selection()
            if not sel:
                return
            idx = tree.index(sel[0])
            edit_quirk(idx)

        def on_clone():
            sel = tree.selection()
            if not sel:
                return
            idx = tree.index(sel[0])
            cloned = dict(self.quirks_data[idx])
            existing = [q['name'] for q in self.quirks_data]
            cloned['name'] = get_unique_quirk_name(cloned.get('name', ''), existing)
            self.quirks_data.append(cloned)
            refresh_list()

        def on_del():
            sel = tree.selection()
            if not sel:
                return
            idx = tree.index(sel[0])
            del self.quirks_data[idx]
            refresh_list()

        def on_clear():
            if not self.quirks_data:
                return
            if messagebox.askyesno("Clear All", "Are you sure you want to clear all quirks?", parent=dlg):
                self.quirks_data.clear()
                refresh_list()

        btn_add_q = tk.Button(btn_frame, text="Add Quirk...", command=on_add, width=12)
        btn_add_q.pack(side=tk.LEFT, padx=2)
        btn_edit_q = tk.Button(btn_frame, text="Edit Quirk...", command=on_edit, width=12)
        btn_edit_q.pack(side=tk.LEFT, padx=2)
        btn_clone_q = tk.Button(btn_frame, text="Clone Quirk", command=on_clone, width=12)
        btn_clone_q.pack(side=tk.LEFT, padx=2)
        btn_del_q = tk.Button(btn_frame, text="Delete", command=on_del, width=10)
        btn_del_q.pack(side=tk.LEFT, padx=2)
        btn_clear_q = tk.Button(btn_frame, text="Clear All", command=on_clear, width=10)
        btn_clear_q.pack(side=tk.LEFT, padx=2)

        menu_blank = tk.Menu(dlg, tearoff=0)
        menu_blank.add_command(label="Add new quirk", command=on_add)
        menu_blank.add_command(label="Clear", command=on_clear)

        menu_item = tk.Menu(dlg, tearoff=0)
        menu_item.add_command(label="Edit quirk", command=on_edit)
        menu_item.add_command(label="Clone quirk", command=on_clone)
        menu_item.add_command(label="Delete quirk", command=on_del)

        def on_tree_right_click(event):
            item = tree.identify_row(event.y)
            if item:
                tree.selection_set(item)
                menu_item.post(event.x_root, event.y_root)
            else:
                menu_blank.post(event.x_root, event.y_root)

        tree.bind("<Button-3>", on_tree_right_click)
        tree.bind("<Button-2>", on_tree_right_click)
        tree.bind("<Double-1>", lambda e: on_edit() if tree.selection() else None)

        btn_save_close_q = tk.Button(dlg, text="Save & Close", command=dlg.destroy, width=15)
        btn_save_close_q.pack(side=tk.BOTTOM, pady=(10, 0))

    def process_model(self, model_file, add_cry=True):
        modelname = model_file.rsplit(".bbmodel", 1)[0]
        model_path = os.path.join(self.base_path, model_file)
        with open(model_path, "r", encoding="utf-8") as model_f:
            fixedmodel = model_f.read()
        original_model = fixedmodel

        is_non_generic_model = not bool(re.search(r'"model_format"\s*:\s*"(?:free|generic)"', fixedmodel))

        if self.fixes_vars["fix_math_expr"].get():
            fixedmodel = fixedmodel.replace("Math.", "math.")
            fixedmodel = re.sub(r"(?i)math\.sin", "Math.sin", fixedmodel)
            fixedmodel = re.sub(r"(?i)math\.cos", "Math.cos", fixedmodel)
            fixedmodel = re.sub(r'-?\bNaN\b', "0", fixedmodel)

        if self.fixes_vars["sound_instruction_keyframes"].get():
            fixedmodel = re.sub(r'"channel"\s*:\s*"sound"\s*,\s*"data_points"\s*:\s*\[\s*\{\s*"effect"\s*:\s*"([a-zA-Z0-9_.]+)"', r'"channel":"timeline","data_points":[{"script":"KeySound(\\"\g<1>\\")"', fixedmodel, flags=re.IGNORECASE)

        if self.fixes_vars["strip_anim_prefix"].get():
            fixedmodel = re.sub(r"animations?\.[^.\"]+\.", "", fixedmodel)
            
        if self.fixes_vars["convert_generic"].get():
            fixedmodel = re.sub(r'"model_format":\s*"[^"]+"', '"model_format":"free"', fixedmodel)
            
        # THE GREAT MATH PURGE. lord have mercy
        if self.fixes_vars["fix_math_expr"].get():
            fixedmodel = re.sub(r'("[xyz]"\s*:\s*"\s*)-(?=[a-zA-Z(])', r'\g<1>0-', fixedmodel)
            fixedmodel = re.sub(r'("[xyz]"\s*:\s*"\s*)\+(?=[a-zA-Z(])', r'\g<1>0+', fixedmodel)
            fixedmodel = re.sub(r'([+\-*/])\s*-\s*([a-zA-Z_][a-zA-Z0-9_.]*|[0-9.]+)(?![a-zA-Z0-9_.]|\()', r'\g<1>(0-\g<2>)', fixedmodel)
            fixedmodel = re.sub(r'\(\s*-\s*(math\.|q\.|query\.|v\.|[0-9])', r'(0-\g<1>', fixedmodel, flags=re.IGNORECASE)
            fixedmodel = re.sub(r'\(\s*\+\s*(math\.|q\.|query\.|v\.|[0-9])', r'(\g<1>', fixedmodel, flags=re.IGNORECASE)

        if self.fixes_vars["emissive_name"].get():
            fixedmodel = fixedmodel.replace("_emissive.png", "_e.png")

        # Fix duplicate names between groups and cubes in the same parent (fixes Mienshao, Charizard)
        try:
            model_data = json.loads(fixedmodel)
            uuid_to_element = {el.get("uuid"): el for el in model_data.get("elements", []) if isinstance(el, dict) and "uuid" in el}
                
            modified_json = False
                
            if self.fixes_vars["base_texture_mapping"].get() and is_non_generic_model:
                # Push shiny and pattern textures to the bottom so the base texture is (hopefully) at index 0 (Fixes Porygon, Arbok)
                if "textures" in model_data and len(model_data["textures"]) > 0:
                    def tex_sort(t):
                        name = t.get("name", "").lower() if isinstance(t, dict) else ""
                        return 1 if any(x in name for x in ["_shiny", "_pattern", "_alpha", "_e."]) else 0
                        
                    model_data["textures"].sort(key=tex_sort)
                    modified_json = True

                if "elements" in model_data:
                    for el in model_data.get("elements", []):
                        if isinstance(el, dict) and "faces" in el:
                            for face in el["faces"].values():
                                if isinstance(face, dict) and face.get("texture") != 0:
                                    face["texture"] = 0
                                    modified_json = True

            uuid_to_group_name = {}
            renamed_elements = {}
            reserved_names = {"Head", "Body", "RightArm", "LeftArm", "RightLeg", "LeftLeg", "RightPants", "LeftPants", "Jacket", "Hat"}
                
            for group in model_data.get("groups", []):
                if isinstance(group, dict) and "uuid" in group and "name" in group:
                    if self.fixes_vars["reserved_names"].get() and group["name"] in reserved_names:
                        group["name"] = group["name"].lower()
                        renamed_elements[group["uuid"]] = group["name"]
                        modified_json = True
                    uuid_to_group_name[group["uuid"]] = group["name"]

            if self.fixes_vars["clean_dedup_textures"].get() and isinstance(model_data.get("textures"), list):
                if clean_textures(model_data, self.base_path, is_non_generic_model):
                    modified_json = True

            def rename_conflicts(nodes):
                nonlocal modified_json
                child_groups = set()
                    
                for node in nodes:
                    if isinstance(node, dict):
                        name = node.get("name", "")
                        if self.fixes_vars["reserved_names"].get() and name in reserved_names:
                            node["name"] = name.lower()
                            renamed_elements[node.get("uuid")] = node["name"]
                            modified_json = True
                            name = node["name"]
                                
                        if not name and "uuid" in node:
                            name = uuid_to_group_name.get(node["uuid"], "")
                        if name:
                            child_groups.add(name)
                    
                for node in nodes:
                    if isinstance(node, str):
                        element = uuid_to_element.get(node)
                        if element and element.get("name") in child_groups:
                            element["name"] = f"{element['name']}_mesh"
                            renamed_elements[element.get("uuid")] = element["name"]
                            modified_json = True
                    elif isinstance(node, dict):
                        children = node.get("children", [])
                        if children:
                            rename_conflicts(children)
                                
            if self.fixes_vars["mesh_conflicts"].get() and "outliner" in model_data:
                rename_conflicts(model_data["outliner"])

            if "animations" not in model_data or not isinstance(model_data["animations"], list):
                model_data["animations"] = []

            baking_enabled = self.bake_math_var.get()
            do_auto_loop = self.fixes_vars["auto_loop_anims"].get()
            do_inst_scripts = self.fixes_vars["sound_instruction_keyframes"].get()
            do_math_fix = self.fixes_vars["fix_math_expr"].get()
            do_math_opt = self.fixes_vars["optimize_math_expr"].get()

            for anim in model_data["animations"]:
                if do_auto_loop:
                    anim_name = anim.get("name", "")
                    if anim_name.endswith(('_idle', '_walk', '_run', '_fly', '_swim', '_dive')) or anim_name == "sleep":
                        if anim.get("loop") != "loop":
                            anim["loop"] = "loop"
                            modified_json = True
                            
                animators = anim.get("animators")
                    
                animator_list = []
                if isinstance(animators, dict):
                    animator_list = animators.values()
                elif isinstance(animators, list):
                    animator_list = animators
                        
                for animator in animator_list:
                    if not isinstance(animator, dict):
                        continue
                            
                    anim_uuid = animator.get("uuid")
                    if anim_uuid and anim_uuid in renamed_elements:
                        animator["name"] = renamed_elements[anim_uuid]
                        modified_json = True
                            
                    for kf in animator.get("keyframes", []):
                        if not isinstance(kf, dict):
                            continue
                        ch = kf.get("channel")

                        if do_inst_scripts and ch in ("timeline", "script", "sound"):
                            for dp in kf.get("data_points", []):
                                if isinstance(dp, dict):
                                    if "script" in dp:
                                        s = dp["script"]
                                        if isinstance(s, str):
                                            new_s = fix_instruction_script(s)
                                            if new_s != s:
                                                dp["script"] = new_s
                                                modified_json = True
                                    elif "effect" in dp:
                                        kf["channel"] = "timeline"
                                        dp["script"] = f'KeySound("{dp["effect"]}");'
                                        del dp["effect"]
                                        modified_json = True
                        elif not baking_enabled and (do_math_fix or do_math_opt) and ch in ("rotation", "position", "scale"):
                            for dp in kf.get("data_points", []):
                                if isinstance(dp, dict):
                                    for coord in ("x", "y", "z"):
                                        val = dp.get(coord)
                                        if isinstance(val, str) and has_math_expr(val):
                                            new_val = fix_math_expr(val) if do_math_fix else val
                                            if do_math_opt:
                                                new_val = optimize_math_expr(new_val)
                                            if new_val != val:
                                                dp[coord] = new_val
                                                modified_json = True

            if add_cry:
                base_cry_name = modelname.split("_")[0]
                cry_anim = None
                for a in model_data["animations"]:
                    if isinstance(a, dict):
                        a_name = a.get("name", "").strip().lower()
                        if a_name == "cry" or a_name.endswith(".cry"):
                            cry_anim = a
                            break

                def has_cry_inst(anim_obj):
                    animators = anim_obj.get("animators")
                    animator_list = []
                    if isinstance(animators, dict):
                        animator_list = animators.values()
                    elif isinstance(animators, list):
                        animator_list = animators
                    for animator in animator_list:
                        if not isinstance(animator, dict):
                            continue
                        for kf in animator.get("keyframes", []):
                            if not isinstance(kf, dict):
                                continue
                            for dp in kf.get("data_points", []):
                                if isinstance(dp, dict):
                                    s = dp.get("script", "")
                                    if isinstance(s, str) and (re.search(r'(?:KeySound|sound)\s*\(\s*["\'][^"\']*\.cry["\']\s*\)', s, re.IGNORECASE) or re.search(r'["\'][^"\']*\.cry["\']', s, re.IGNORECASE)):
                                        return True
                                    eff = dp.get("effect", "")
                                    if isinstance(eff, str) and ".cry" in eff:
                                        return True
                    return False

                cry_inst_script = f'KeySound("pokemon.{base_cry_name}.cry");'

                if cry_anim is not None:
                    if not has_cry_inst(cry_anim):
                        animators = cry_anim.get("animators")
                        target_effects = None
                        if isinstance(animators, dict):
                            for k, anim_entry in animators.items():
                                if isinstance(anim_entry, dict) and (anim_entry.get("type") == "effect" or k == "effects"):
                                    target_effects = anim_entry
                                    break
                            if target_effects is None:
                                target_effects = {
                                    "name": "Effects",
                                    "type": "effect",
                                    "keyframes": []
                                }
                                animators["effects"] = target_effects
                        elif isinstance(animators, list):
                            for anim_entry in animators:
                                if isinstance(anim_entry, dict) and anim_entry.get("type") == "effect":
                                    target_effects = anim_entry
                                    break
                            if target_effects is None:
                                target_effects = {
                                    "name": "Effects",
                                    "type": "effect",
                                    "keyframes": []
                                }
                                animators.append(target_effects)
                        else:
                            target_effects = {
                                "name": "Effects",
                                "type": "effect",
                                "keyframes": []
                            }
                            cry_anim["animators"] = {"effects": target_effects}

                        target_effects.setdefault("keyframes", []).append({
                            "channel": "timeline",
                            "data_points": [{"script": cry_inst_script}],
                            "uuid": str(uuid.uuid4()),
                            "time": 0.0,
                            "color": -1,
                            "interpolation": "linear"
                        })
                        target_effects["keyframes"].sort(key=lambda k: k.get("time", 0.0) if isinstance(k, dict) else 0.0)
                        modified_json = True
                else:
                    new_cry_anim = {
                        "uuid": str(uuid.uuid4()),
                        "name": "cry",
                        "loop": "once",
                        "override": False,
                        "length": 1,
                        "snapping": 24,
                        "selected": False,
                        "animators": {
                            "effects": {
                                "name": "Effects",
                                "type": "effect",
                                "keyframes": [
                                    {
                                        "channel": "timeline",
                                        "data_points": [
                                            {
                                                "script": cry_inst_script
                                            }
                                        ],
                                        "uuid": str(uuid.uuid4()),
                                        "time": 0.0,
                                        "color": -1,
                                        "interpolation": "linear",
                                    }
                                ],
                            }
                        },
                    }
                    model_data["animations"].append(new_cry_anim)
                    modified_json = True

            if baking_enabled:
                bake_rate = BAKE_PRESETS.get(self.bake_quality_var.get(), BAKE_PRESETS["Quality"])[0]
                bake_interp = self.bake_interp_var.get()
                bake_report = bake_model_animations(model_data, rate=bake_rate, interpolation=bake_interp)
                if bake_report:
                    modified_json = True

            if self.fixes_vars["prune_empty"].get():
                kfs_pruned, anims_pruned, ch_pruned = optimize_model_data(model_data)
                if kfs_pruned > 0 or anims_pruned > 0 or ch_pruned > 0:
                    modified_json = True
                    
            fixedmodel = json.dumps(model_data, separators=(',', ':'), ensure_ascii=False)
        except Exception as e:
            print(f"Could not resolve mesh name conflicts: {e}")

        if fixedmodel != original_model:
            try:
                backup_model(self.base_path, model_file, original_model)
            except Exception as e:
                print(f"Could not back up the model: {e}")
            with open(model_path, "w", encoding="utf-8") as model_f:
                model_f.write(fixedmodel)

    def run_setup(self):
        self.show_status("")
        model_file = self.model_var.get()
        if not model_file:
            self.show_status("Error: Please select a .bbmodel file first.", "red")
            return
            
        poser_display = self.poser_var.get()
        if not poser_display:
            self.show_status("Error: Please select a Poser.", "red")
            return
            
        poser = self.poser_mapping.get(poser_display, poser_display)
        
        modelname = model_file.rsplit(".bbmodel", 1)[0]
        # Parser for stuff like "mr_mime" -> "Mr Mime", less useful now that the user can type their own name but keeping it for fallback
        pokename = modelname.replace("_", " ").title()
        
        head_suffix = self.head_var.get().strip()
        if not head_suffix or head_suffix.strip("[]\"' ").upper() in ("NONE", "NIL"):
            headpath = '"NONE"'
        else:
            prefix = self.head_prefix_var.get()
            # Clean up double dots if a bracket path follows a dot (e.g. models.granbull.['body'])
            if head_suffix.startswith("[") and prefix.endswith("."):
                prefix = prefix[:-1]
                
            # Fixes groups with protected group names (Fixes Gallade's head)
            headpath = f"{prefix}{head_suffix}"
            for res in ["Head", "Body", "RightArm", "LeftArm", "RightLeg", "LeftLeg", "RightPants", "LeftPants", "Jacket", "Hat"]:
                headpath = headpath.replace(f".{res}", f".{res.lower()}").replace(f"['{res}']", f"['{res.lower()}']")

        scale = self.scale_var.get().strip() or "1"
        camheight = self.camheight_var.get().strip() or "1"
        nameplatepivot = self.nameplatepivot_var.get().strip() or "0"
        pdollscale = self.pdollscale_var.get().strip() or "1"
        speedscale_val = "true" if self.speedscale_var.get() else "false"
        movespeed = self.movespeed_var.get().strip() or "0.35"
        customcry_val = "true" if self.customcry_var.get() else "false"
        crosshair_val = "true" if self.crosshair_var.get() else "false"
            
        try:
            avatar_path = os.path.join(self.base_path, "avatar.json")
            with open(avatar_path, "r", encoding="utf-8") as f:
                meta = json.load(f)

            user_name = self.avatar_name_var.get().strip()
            meta["name"] = user_name if user_name else pokename.capitalize()
            
            user_desc = self.desc_text.get("1.0", tk.END).rstrip("\r\n")
            if user_desc.strip():
                meta["description"] = user_desc
            else:
                meta["description"] = f"{meta['name']} from Cobblemon.   \nUses the GS animblend library and Katt keybind config"
            
            color_val = self.icon_color_var.get().strip()
            if color_val:
                if not color_val.startswith("#"):
                    color_val = "#" + color_val
                meta["color"] = color_val
            else:
                meta["color"] = "#ffffff"

            meta.setdefault("autoScripts", [])
            while len(meta["autoScripts"]) < 3:
                meta["autoScripts"].append("")
            meta["autoScripts"][2] = f"Poser/{poser}"
            if self.extra_anims_var.get():
                if "Poser/Extras" not in meta["autoScripts"]:
                    meta["autoScripts"].append("Poser/Extras")
            else:
                meta["autoScripts"] = [s for s in meta["autoScripts"] if s != "Poser/Extras"]

            with open(avatar_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, indent=4)
                
            self.process_model(model_file)

            config_path = os.path.join(self.base_path, "config.lua")
            if not os.path.exists(config_path):
                self.show_status("Error: config.lua not found in avatar folder.", "red")
                return

            with open(config_path, 'r', encoding="utf-8") as f:
                config_content = f.read()

            config_content = re.sub(r'modelname\s*=\s*".*?"', f'modelname = "{modelname}"', config_content)
            config_content = re.sub(r'\["head"\]\s*=\s*[^,\n\r]+', f'["head"] = {headpath}', config_content)
            config_content = re.sub(r'pokescale\s*=\s*[0-9.-]+', f'pokescale = {scale}', config_content)
            config_content = re.sub(r'camheight\s*=\s*[0-9.-]+', f'camheight = {camheight}', config_content)
            config_content = re.sub(r'nameplatepivot\s*=\s*[0-9.-]+', f'nameplatepivot = {nameplatepivot}', config_content)
            config_content = re.sub(r'pdollscale\s*=\s*[0-9.-]+', f'pdollscale = {pdollscale}', config_content)
            config_content = re.sub(r'speedscale\s*=\s*(true|false)', f'speedscale = {speedscale_val}', config_content)
            config_content = re.sub(r'movespeed\s*=\s*[0-9.-]+', f'movespeed = {movespeed}', config_content)
            config_content = re.sub(r'customcry\s*=\s*(true|false)', f'customcry = {customcry_val}', config_content)
            config_content = re.sub(r'crosshairAdjust\s*=\s*(true|false)', f'crosshairAdjust = {crosshair_val}', config_content)

            def replace_lua_var(content, var_name, new_val_str):
                m = re.search(r'(' + re.escape(var_name) + r'\s*=\s*)', content)
                if not m:
                    return content, False
                start_idx = m.end()
                val_start = content[start_idx:].lstrip()
                offset = len(content[start_idx:]) - len(val_start)
                actual_start = start_idx + offset
                if val_start.startswith('{'):
                    depth = 0
                    end_idx = actual_start
                    for i in range(actual_start, len(content)):
                        if content[i] == '{':
                            depth += 1
                        elif content[i] == '}':
                            depth -= 1
                            if depth == 0:
                                end_idx = i + 1
                                break
                    return content[:m.start()] + f"{var_name} = " + new_val_str + content[end_idx:], True
                else:
                    end_m = re.search(r'[,;\n\r]', content[actual_start:])
                    end_idx = (actual_start + end_m.start()) if end_m else len(content)
                    return content[:m.start()] + f"{var_name} = " + new_val_str + content[end_idx:], True

            if re.search(r'\banimatedParts\b', config_content):
                parts_lua = "nil"
                if self.anim_textures_data:
                    parts_lua = "{\n"
                    for item in self.anim_textures_data:
                        ip = item['part'] if item['part'] else "nil"
                        it = item['animtexname'] if item['animtexname'] else ""
                        ifm = item['framenumber']
                        ifps = item['animfps']
                        iem = "true" if item['animemissive'] else "false"
                        parts_lua += f'\t\t\t{{\n\t\t\t\tpart = {ip},\n\t\t\t\tanimtexname = "{it}",\n\t\t\t\tframenumber = {ifm},\n\t\t\t\tanimfps = {ifps},\n\t\t\t\tanimemissive = {iem}\n\t\t\t}},\n'
                    parts_lua += "\t\t}"

                if "animatedPart =" in config_content:
                    config_content = re.sub(r'(\s*--[^\n\r]*\n)*\s*animatedPart\s*=[^\n\r]*\n', '', config_content)
                    config_content = re.sub(r'(\s*--[^\n\r]*\n)*\s*animtexname\s*=[^\n\r]*\n', '', config_content)
                    config_content = re.sub(r'(\s*--[^\n\r]*\n)*\s*framenumber\s*=[^\n\r]*\n', '', config_content)
                    config_content = re.sub(r'(\s*--[^\n\r]*\n)*\s*animfps\s*=[^\n\r]*\n', '', config_content)
                    config_content = re.sub(r'(\s*--[^\n\r]*\n)*\s*animemissive\s*=[^\n\r]*\n', '', config_content)

                config_content, _ = replace_lua_var(config_content, "animatedParts", parts_lua)

            if "require(\"Pokemon.quirks\")[1]" in config_content or "require('Pokemon.quirks')[1]" in config_content:
                parts = re.split(r'(local\s+addquirk\s*=\s*require\(["\']Pokemon\.quirks["\']\)\[1\])', config_content)
                if len(parts) >= 3:
                    before_quirks = parts[0] + parts[1]
                    after_quirks_sec = parts[2]
                    ret_split = re.split(r'(return\s+config)', after_quirks_sec)
                    if len(ret_split) >= 2:
                        quirks_body = ret_split[0]
                        return_stmt = ret_split[1] + (ret_split[2] if len(ret_split) > 2 else "")
                        
                        preserved_lines = []
                        for line in quirks_body.splitlines():
                            stripped = line.strip()
                            if not re.match(r'^addquirk\s*\(', stripped):
                                preserved_lines.append(line)
                                
                        header = "\n".join(preserved_lines).rstrip()
                        
                        quirk_lines = []
                        for q in self.quirks_data:
                            q_name = q['name']
                            raw_anim = q.get('anim') or q_name
                            q_anim = format_anim_ref(raw_anim)
                            q_min = q.get('min', 8.0)
                            q_max = q.get('max', 30.0)
                            raw_pose = q.get('pose', '') or ''
                            q_pose = format_anim_ref(raw_pose) if raw_pose.strip() else ""

                            min_s = fmt_num(q_min)
                            max_s = fmt_num(q_max)

                            if q_pose:
                                quirk_lines.append(f'\taddquirk("{q_name}", {q_anim}, {min_s}, {max_s}, {q_pose})')
                            elif q_min != 8.0 or q_max != 30.0:
                                quirk_lines.append(f'\taddquirk("{q_name}", {q_anim}, {min_s}, {max_s})')
                            else:
                                quirk_lines.append(f'\taddquirk("{q_name}", {q_anim})')

                        quirk_calls = "\n".join(quirk_lines)
                        if header and quirk_calls:
                            new_sec = header + "\n" + quirk_calls + "\n\n"
                        elif quirk_calls:
                            new_sec = "\n" + quirk_calls + "\n\n"
                        elif header:
                            new_sec = header + "\n\n"
                        else:
                            new_sec = "\n\n"

                        config_content = before_quirks + new_sec + return_stmt

            with open(config_path, 'w', encoding="utf-8") as f:
                f.write(config_content)
                
            if self.customcry_var.get() and self.cryfile_var.get():
                cry_src = self.cryfile_var.get()
                if os.path.exists(cry_src):
                    base_cry_name = modelname.split("_")[0]
                    cry_dst = os.path.join(self.base_path, f"{base_cry_name}_cry.ogg")
                    try:
                        if os.path.abspath(cry_src) != os.path.abspath(cry_dst):
                            shutil.copy2(cry_src, cry_dst)
                        self.cryfile_var.set(cry_dst)
                    except shutil.SameFileError:
                        pass

            self.show_status("Setup complete!", "green")
            
        except Exception as e:
            self.show_status(f"Error: {str(e)}", "red")


FIX_GROUPS = [
    ("Math & Animation", [
        ("fix_math_expr", "Fix Math Syntax Errors", "Fixes syntax errors in Molang math (missing operands, NaN, operators, etc.)."),
        ("optimize_math_expr", "Optimize Math Animations", "Rewrites math keyframes into cheaper Lua: same animation, about half the instructions. Not needed when baking."),
        ("sound_instruction_keyframes", "Fix Sound & Instruction Keyframes", "Converts Bedrock sound channels and Molang instructions to KeySound. Fixes crashes on flying Pokémon wing flaps and sound effects."),
        ("auto_loop_anims", "Auto-Loop Standard Animations", "Sets standard animation cycles (idle, walk, run, fly, swim, sleep) to loop continuously. Fixes some t-posing problems."),
        ("strip_anim_prefix", "Strip Animation Prefixes", "Removes prefixes (e.g. 'animation.pokemon.') from animation names. Fixes some t-posing problems."),
    ]),
    ("Model & Structure", [
        ("convert_generic", "Convert to Generic Model", "Converts the model format to Generic, which Figura needs."),
        ("reserved_names", "Fix Reserved Group Names", "Lowercases reserved group names (Head, Body, LeftArm, etc.). Fixes certain invisible body parts or parts following vanilla movement."),
        ("mesh_conflicts", "Fix Mesh Name Conflicts", "Renames meshes that share the same name as their parent group. Fixes animation and script issues."),
        ("prune_empty", "Clean Up Empty Animation Data", "Removes redundant keyframes and empty animators to shrink the file."),
    ]),
    ("Textures", [
        ("base_texture_mapping", "Fix Base Texture & Face Mapping", "Puts the base texture first and points every face at it. Fixes shiny or swapped textures on Bedrock models."),
        ("clean_dedup_textures", "Clean & Deduplicate Textures", "Fixes texture sizes and UV stretching after converting from Bedrock, and merges duplicate textures."),
        ("emissive_name", "Fix Emissive Texture Names", "Renames '_emissive.png' to '_e.png' to match Figura's standard."),
    ]),
]
ANIMATION_FIXES = {"fix_math_expr", "optimize_math_expr", "sound_instruction_keyframes", "auto_loop_anims", "strip_anim_prefix"}
FIX_PRESETS = {
    "Recommended": lambda key: True,
    "Animations only": lambda key: key in ANIMATION_FIXES,
    "None": lambda key: False,
}
NUMBER_FIELDS = ("scale_var", "camheight_var", "nameplatepivot_var", "pdollscale_var", "movespeed_var")
BAD_BG, OK_BG = "#ffd6d6", "white"


TEMPLATE_SCRIPT_DIRS = ("pokemon", "poser")
TEMPLATE_SCRIPTS = ("config", "keybindanims")
SCRIPT_DIR = "Extra"          
DISABLED_EXT = ".disabled"    
SCRIPT_SKIP_DIRS = {BACKUP_DIR.lower(), ".git", "__pycache__"}


def is_template_script(name):
    low = name.replace("\\", "/").lower()
    return low in TEMPLATE_SCRIPTS or ("/" in low and low.split("/")[0] in TEMPLATE_SCRIPT_DIRS)


def script_key(name):
    name = name.replace("\\", "/").strip()
    return (name[:-4] if name.lower().endswith(".lua") else name).lower()


def read_avatar_json(base):
    with open(os.path.join(base, "avatar.json"), "r", encoding="utf-8") as f:
        return json.load(f)


def write_avatar_json(base, meta):
    with open(os.path.join(base, "avatar.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=4)


def set_auto_script(base, name, on):
    meta = read_avatar_json(base)
    auto = [a for a in meta.get("autoScripts", []) if not (isinstance(a, str) and script_key(a) == script_key(name))]
    if on:
        auto.append(name)
    meta["autoScripts"] = auto
    write_avatar_json(base, meta)


def list_user_scripts(base):
    try:
        auto = [a for a in read_avatar_json(base).get("autoScripts", []) if isinstance(a, str)]
    except Exception:
        auto = []
    auto_keys = {script_key(a) for a in auto}
    found = {}
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d.lower() not in SCRIPT_SKIP_DIRS]
        for f in files:
            low = f.lower()
            if low.endswith(".lua"):
                disabled, stem = False, f[:-4]
            elif low.endswith(DISABLED_EXT):
                disabled, stem = True, f[:-len(DISABLED_EXT)]
            else:
                continue
            rel = os.path.relpath(os.path.join(root, stem), base).replace("\\", "/")
            if is_template_script(rel):
                continue
            key = rel.lower()
            if not disabled and key not in auto_keys:
                continue
            if key in found and not found[key]["disabled"]:
                continue
            found[key] = {"name": rel, "path": os.path.join(root, f), "disabled": disabled,
                          "auto": key in auto_keys and not disabled, "missing": False}
    for a in auto:
        k = script_key(a)
        if k and not is_template_script(k) and k not in found:
            found[k] = {"name": a, "path": None, "disabled": False, "auto": True, "missing": True}
    return sorted(found.values(), key=lambda i: i["name"].lower())


def format_name(fmt):
    return {"free": "Generic", "generic": "Generic", "bedrock": "Bedrock", "bedrock_old": "Bedrock (old)"}.get(fmt, fmt)


def analyze_model(path):
    info = {"ok": False}
    try:
        with open(path, "r", encoding="utf-8") as f:
            text = f.read()
        data = json.loads(text)
    except Exception as e:
        info["error"] = str(e)
        return info
    anims = data.get("animations", []) or []
    math_kfs = kfs = 0
    lengths = {}
    for a in anims:
        lengths[a.get("name", "?")] = a.get("length", 0)
        animators = a.get("animators", {})
        for an in (animators.values() if isinstance(animators, dict) else animators or []):
            for kf in an.get("keyframes", []) or []:
                kfs += 1
                if kf.get("channel") in ("rotation", "position", "scale") and any(has_math_expr(v) for dp in kf.get("data_points", []) if isinstance(dp, dict) for v in dp.values()):
                    math_kfs += 1
    info.update(
        ok=True, text=text,
        format=(data.get("meta", {}) or {}).get("model_format", "?"),
        textures=len(data.get("textures", []) or []),
        elements=len(data.get("elements", []) or []),
        animations=len(anims), keyframes=kfs, math_keyframes=math_kfs, lengths=lengths,
        optimized=text.count(ANIM_TIME_FAST),
        slow_time=len(re.findall(r'\b(?:q|query)\.anim_time\b', text)),
        size_kb=len(text.encode("utf-8")) / 1024,
    )
    return info


class AvatarBuilderAppV2(AvatarBuilderApp):
    def __init__(self, root, base_path=None, model_file=None):
        self.last_run_backup = None
        self._sized = False
        self._preset_busy = False
        self.model_only = False
        self._initial_model = None
        if model_file:
            self.use_model_file(model_file)
            base_path = os.path.dirname(os.path.abspath(model_file))
        super().__init__(root, base_path)
        try:
            if not self.root.winfo_exists():
                return
        except tk.TclError:
            return
        if self._initial_model and not self.model_only and self._initial_model in self.model_cb["values"]:
            self.model_var.set(self._initial_model)
            self.on_model_select()
        self.root.bind("<Control-Return>", lambda e: self.run_setup())
        self.root.bind("<F5>", lambda e: self.refresh_models())

    @staticmethod
    def is_template_dir(path):
        return os.path.exists(os.path.join(path, "avatar.json")) and os.path.exists(os.path.join(path, "config.lua"))

    def use_model_file(self, path):
        folder = os.path.dirname(os.path.abspath(path))
        self.base_path = folder
        self._initial_model = os.path.basename(path)
        self.model_only = not self.is_template_dir(folder)

    def choose_avatar_dir(self, is_valid):
        if self.model_only:
            return True
        self.root.withdraw()
        f = filedialog.askopenfilename(parent=self.root, title="Select a .bbmodel",
                                       filetypes=[("Blockbench models", "*.bbmodel")])
        self.root.update()
        if not f:
            return False
        self.use_model_file(f)
        self.root.deiconify()
        return True

    def change_model_file(self):
        f = filedialog.askopenfilename(parent=self.root, title="Select a .bbmodel", initialdir=self.base_path,
                                       filetypes=[("Blockbench models", "*.bbmodel")])
        if f:
            self.base_path = os.path.dirname(os.path.abspath(f))
            self.model_var.set(os.path.basename(f))
            self.last_run_backup = None
            self.undo_btn.config(state=tk.DISABLED)
            self.on_model_select()

    def setup_ui(self):
        self.root.title("Cobblemon Avatar Setup v1.3")
        style = ttk.Style(self.root)
        style.configure("Hint.TLabel", foreground="#b35c00")

        bottom = tk.Frame(self.root, padx=12, pady=6)
        bottom.pack(side=tk.BOTTOM, fill=tk.X)
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=(8, 0))
        self.nb.enable_traversal()

        self.tabs = {}
        self.number_entries = {}
        self.toggle_speed_fn = self.toggle_cry_fn = lambda: None
        if self.model_only:
            self.build_model_header()
            pages = (("fixes", "Fixes"), ("bake", "Baking"))
        else:
            pages = (("avatar", "Avatar"), ("look", "Appearance"), ("anim", "Animations"), ("scripts", "Scripts"),
                     ("fixes", "Fixes"), ("backups", "Backups"))
        for key, title in pages:
            sf = ScrollFrame(self.nb, padx=14, pady=10)
            self.nb.add(sf.outer, text=title)
            self.tabs[key] = sf
        self.scroll = self.tabs[pages[0][0]]
        self.page = self.scroll.inner

        if self.model_only:
            self.model_var = tk.StringVar(value=self._initial_model or "")
            self.build_fixes_tab(self.tabs["fixes"].inner)
            self.build_bake_section(self.tabs["bake"].inner)
        else:
            self.build_avatar_tab(self.tabs["avatar"].inner)
            self.build_look_tab(self.tabs["look"].inner)
            self.build_anim_tab(self.tabs["anim"].inner)
            self.build_scripts_tab(self.tabs["scripts"].inner)
            self.build_fixes_tab(self.tabs["fixes"].inner)
            self.build_backups_tab(self.tabs["backups"].inner)
        self.build_bottom(bottom)

        for name in NUMBER_FIELDS:
            getattr(self, name).trace_add("write", lambda *a: self.validate_numbers())
        for v in self.fixes_vars.values():
            v.trace_add("write", lambda *a: self.on_fix_changed())
        self.bake_math_var.trace_add("write", lambda *a: self.update_bake_state())
        self.speedscale_var.trace_add("write", lambda *a: self.toggle_speed_fn())
        self.customcry_var.trace_add("write", lambda *a: self.toggle_cry_fn())
        if hasattr(self, "cry_name"):
            self.cryfile_var.trace_add("write", lambda *a: self.cry_name.config(text=os.path.basename(self.cryfile_var.get()) or "no file chosen"))
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.on_tab_changed())

        self.update_portrait_ui_state()
        self.update_animated_textures_ui_state()
        self.update_bake_state()
        self.on_fix_changed()
        self.update_window_minsize()

    def section(self, parent, title):
        lf = tk.LabelFrame(parent, text=title, font=("Segoe UI", 9, "bold"), padx=10, pady=6)
        lf.pack(fill=tk.X, pady=(0, 8))
        lf.columnconfigure(1, weight=1)
        return lf

    def row(self, parent, r, label, widget, tip=None):
        lbl = tk.Label(parent, text=label)
        lbl.grid(row=r, column=0, sticky="w", pady=2, padx=(0, 8))
        widget.grid(row=r, column=1, sticky="ew", pady=2)
        if tip:
            Tooltip(lbl, tip)
            Tooltip(widget, tip)
        return lbl

    def build_avatar_tab(self, page):
        sec = self.section(page, "Model")
        top = tk.Frame(sec)
        self.model_var = tk.StringVar()
        self.model_cb = ttk.Combobox(top, textvariable=self.model_var, state="readonly", width=30)
        self.model_cb.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.model_cb.bind("<<ComboboxSelected>>", self.on_model_select)
        tk.Button(top, text="Refresh", width=8, command=self.refresh_models).pack(side=tk.LEFT, padx=(5, 0))
        self.row(sec, 0, ".bbmodel:", top, "Your Pokémon's model. F5 refreshes the list.")
        self.summary_lbl = tk.Label(sec, text="", justify=tk.LEFT, anchor="w", fg="#444")
        self.summary_lbl.grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.hints_frame = tk.Frame(sec)
        self.hints_frame.grid(row=2, column=0, columnspan=2, sticky="w")

        sec = self.section(page, "Wardrobe")
        self.name_entry = tk.Entry(sec, textvariable=self.avatar_name_var, width=34, font=("Segoe UI", 9))
        self.row(sec, 0, "Name:", self.name_entry, "The display name of your avatar in the Figura wardrobe menu.")
        self.desc_text = tk.Text(sec, width=34, height=2, wrap=tk.WORD, font=("Segoe UI", 9))
        self.desc_text.bind("<KeyRelease>", self.on_desc_modified)
        self.desc_text.bind("<<Modified>>", self.on_desc_modified)
        lbl = self.row(sec, 1, "Description:", self.desc_text, "The description shown for your avatar in the Figura wardrobe menu.")
        lbl.grid(sticky="nw")

        sec = self.section(page, "Rig")
        f = tk.Frame(sec)
        self.poser_var = tk.StringVar()
        self.poser_cb = ttk.Combobox(f, textvariable=self.poser_var, state="readonly", width=24)
        self.poser_cb.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(f, text="Auto", width=8, command=self.auto_detect_poser).pack(side=tk.LEFT, padx=(5, 0))
        self.row(sec, 0, "Poser:", f, "Which animation poser script to use, based on the model's animation set.")
        f = tk.Frame(sec)
        self.head_prefix_var = tk.StringVar()
        tk.Label(f, textvariable=self.head_prefix_var, fg="gray").pack(side=tk.LEFT)
        self.head_var = tk.StringVar()
        tk.Entry(f, textvariable=self.head_var, width=12).pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Button(f, text="Auto", width=8, command=self.auto_find_head_path).pack(side=tk.LEFT, padx=(5, 0))
        self.row(sec, 1, "Head group:", f, "Path to the head group in the model, so the head looks where the player looks.")

        tk.Label(page, text="Based on the work of kcin2001\nMade with ♥ by Granbull", fg="grey", font=("Segoe UI", 8)).pack(side=tk.BOTTOM, pady=(4, 0))

    def build_model_header(self):
        head = tk.Frame(self.root, padx=14, pady=8)
        head.pack(side=tk.TOP, fill=tk.X, before=self.nb)
        top = tk.Frame(head)
        top.pack(fill=tk.X)
        tk.Button(top, text="Change...", width=9, command=self.change_model_file).pack(side=tk.RIGHT)
        tk.Label(top, text="Model:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        self.model_path_lbl = tk.Label(top, text="", anchor="w")
        self.model_path_lbl.pack(side=tk.LEFT, padx=(6, 0), fill=tk.X, expand=True)
        self.model_path_tip = Tooltip(self.model_path_lbl, "")
        self.summary_lbl = tk.Label(head, text="", justify=tk.LEFT, anchor="w", fg="#444")
        self.summary_lbl.pack(anchor="w", pady=(4, 0))
        self.hints_frame = tk.Frame(head)
        self.hints_frame.pack(anchor="w")

    def build_look_tab(self, page):
        sec = self.section(page, "Size & Camera")
        for r, (var, label, tip) in enumerate((
                ("scale_var", "Pokémon scale:", "Changes the scale of the model in-game."),
                ("camheight_var", "Camera height:", "First- and third-person eye height, to match the model's height."),
                ("nameplatepivot_var", "Nameplate pivot:", "Vertical offset of the nameplate above the model."),
                ("pdollscale_var", "Paperdoll scale:", "Scale of the avatar in the inventory and Figura's paperdoll."))):
            e = tk.Entry(sec, textvariable=getattr(self, var), width=10)
            self.row(sec, r, label, e, tip)
            e.grid(sticky="w")
            self.number_entries[var] = e

        sec = self.section(page, "Icons")
        self.player_icon_btn = tk.Button(sec, text="Browse...", command=self.browse_player_icon)
        self.player_icon_label = self.row(sec, 0, "Player icon:", self.player_icon_btn,
                                          "An image shown as your avatar's icon in the Figura menu and the player list (TAB). Squared and optimized automatically.")
        self.player_icon_btn.grid(sticky="w")
        f = tk.Frame(sec)
        self.color_entry = tk.Entry(f, textvariable=self.icon_color_var, width=9)
        self.color_entry.pack(side=tk.LEFT, padx=(0, 5))
        self.color_entry.bind("<KeyRelease>", self.on_color_text_change)
        self.color_preview_btn = tk.Button(f, text="       ", relief=tk.RAISED, bg=self.icon_color_var.get(),
                                           activebackground=self.icon_color_var.get(), command=self.pick_icon_color, cursor="hand2")
        self.color_preview_btn.pack(side=tk.LEFT)
        self.row(sec, 1, "Figura icon color:", f, "Color of the Figura triangle next to your name, and of the text in the Figura menu.")
        f.grid(sticky="w")

        sec = self.section(page, "Animated Textures")
        self.anim_tex_summary = tk.Label(sec, text="", justify=tk.LEFT, anchor="w")
        self.anim_tex_summary.grid(row=0, column=0, columnspan=2, sticky="w")
        self.btn_anim_tex = tk.Button(sec, text="Edit Animated Textures...", width=24, command=lambda: self.open_and_wait(self.open_animated_textures_dialog))
        self.btn_anim_tex.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.anim_tex_tooltip = Tooltip(self.btn_anim_tex, "", allow_disabled=True)

    def build_anim_tab(self, page):
        sec = self.section(page, "Movement")
        f = tk.Frame(sec)
        tk.Checkbutton(f, text="Scale walk/run speed", variable=self.speedscale_var).pack(side=tk.LEFT)
        tk.Label(f, text="Speed:").pack(side=tk.LEFT, padx=(10, 2))
        self.speed_entry = tk.Entry(f, textvariable=self.movespeed_var, width=6)
        self.speed_entry.pack(side=tk.LEFT)
        self.number_entries["movespeed_var"] = self.speed_entry
        f.grid(row=0, column=0, columnspan=2, sticky="w")
        Tooltip(f, "Scales walk/run animation speed based on your Minecraft velocity.")
        chk = tk.Checkbutton(sec, text="Extra animations (riding, sneaking)", variable=self.extra_anims_var)
        chk.grid(row=1, column=0, columnspan=2, sticky="w")
        Tooltip(chk, "Enables the 'Extras' poser, which adds the 'riding', 'ground_idle_sneak' and 'ground_walk_sneak' animations.")

        def toggle_speed():
            self.speed_entry.config(state=tk.NORMAL if self.speedscale_var.get() else tk.DISABLED)
        self.toggle_speed_fn = toggle_speed

        sec = self.section(page, "Cry")
        f = tk.Frame(sec)
        tk.Checkbutton(f, text="Custom cry", variable=self.customcry_var).pack(side=tk.LEFT)
        self.cry_btn = tk.Button(f, text="Browse...", command=self.select_cry)
        self.cry_btn.pack(side=tk.LEFT, padx=(10, 5))
        self.cry_name = tk.Label(f, text="no file chosen", fg="gray")
        self.cry_name.pack(side=tk.LEFT)
        f.grid(row=0, column=0, columnspan=2, sticky="w")
        Tooltip(f, "A custom sound (.ogg) played with your avatar's cry animation.")

        def toggle_cry():
            on = self.customcry_var.get()
            self.cry_btn.config(state=tk.NORMAL if on else tk.DISABLED)
            if on and not self.cryfile_var.get() and self.model_var.get():
                modelname = self.model_var.get().rsplit(".bbmodel", 1)[0]
                for cand in (f"{modelname.split('_')[0]}_cry.ogg", f"{modelname}_cry.ogg"):
                    p = os.path.join(self.base_path, cand)
                    if os.path.exists(p):
                        self.cryfile_var.set(p)
                        break
        self.toggle_cry_fn = toggle_cry

        self.build_bake_section(page)

        sec = self.section(page, "Quirks")
        self.quirks_summary = tk.Label(sec, text="", justify=tk.LEFT, anchor="w")
        self.quirks_summary.grid(row=0, column=0, columnspan=2, sticky="w")
        tk.Button(sec, text="Edit Quirks...", width=24, command=lambda: self.open_and_wait(self.open_quirks_dialog)).grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def build_bake_section(self, page):
        sec = self.section(page, "Animation Baking")
        self.bake_chk = tk.Checkbutton(sec, text="Bake math animations", variable=self.bake_math_var, font=("Segoe UI", 9, "bold"))
        self.bake_chk.grid(row=1, column=0, columnspan=2, sticky="w")
        Tooltip(self.bake_chk, "Turns math curves into normal keyframes. Fixes 'resource limits' errors, but adds a few KB.")
        self.bake_widgets = []
        for i, (name, (rate, desc)) in enumerate(BAKE_PRESETS.items()):
            rb = tk.Radiobutton(sec, text=f"{name}  ({rate} keyframes a second)", variable=self.bake_quality_var, value=name)
            rb.grid(row=2 + i, column=0, columnspan=2, sticky="w", padx=(20, 0))
            Tooltip(rb, desc)
            self.bake_widgets.append(rb)
        f = tk.Frame(sec)
        lbl = tk.Label(f, text="Curve:")
        lbl.pack(side=tk.LEFT)
        self.bake_interp_cb = ttk.Combobox(f, textvariable=self.bake_interp_var, values=["Linear", "Smooth", "Bézier", "Step"], state="readonly", width=8)
        self.bake_interp_cb.pack(side=tk.LEFT, padx=(4, 0))
        f.grid(row=5, column=0, columnspan=2, sticky="w", padx=(20, 0), pady=(2, 0))
        Tooltip(lbl, "How Figura moves between baked keyframes. Linear makes smaller files.")
        self.bake_widgets.append(lbl)

    def build_fixes_tab(self, page):
        f = tk.Frame(page)
        f.pack(fill=tk.X, pady=(0, 8))
        tk.Label(f, text="Preset:").pack(side=tk.LEFT)
        self.fix_preset_var = tk.StringVar(value="Recommended")
        cb = ttk.Combobox(f, textvariable=self.fix_preset_var, values=list(FIX_PRESETS), state="readonly", width=16)
        cb.pack(side=tk.LEFT, padx=(5, 0))
        cb.bind("<<ComboboxSelected>>", lambda e: self.apply_fix_preset())
        for title, items in FIX_GROUPS:
            sec = self.section(page, title)
            for r, (key, label, tip) in enumerate(items):
                chk = tk.Checkbutton(sec, text=label, variable=self.fixes_vars[key], anchor="w")
                chk.grid(row=r, column=0, columnspan=2, sticky="w")
                Tooltip(chk, tip)

    def build_scripts_tab(self, page):
        f = tk.Frame(page)
        f.pack(fill=tk.BOTH, expand=True)
        sb = tk.Scrollbar(f, orient=tk.VERTICAL)
        self.script_tree = ttk.Treeview(f, columns=("script", "state"), show="headings", height=8, selectmode="browse", yscrollcommand=sb.set)
        sb.config(command=self.script_tree.yview)
        self.script_tree.heading("script", text="Script")
        self.script_tree.heading("state", text="State")
        self.script_tree.column("script", width=210, anchor="w")
        self.script_tree.column("state", width=120, anchor="w")
        self.script_tree.tag_configure("disabled", foreground="gray")
        self.script_tree.tag_configure("missing", foreground="#c00000")
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.script_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.script_tree.bind("<<TreeviewSelect>>", lambda e: self.update_script_buttons())
        self.script_tree.bind("<Button-1>", self.on_script_click)
        self.script_click = (None, 0)
        self.script_tree.bind("<Delete>", lambda e: self.remove_script())

        btns = tk.Frame(page)
        btns.pack(anchor="w", pady=(8, 0))
        b = tk.Button(btns, text="Add Scripts...", width=14, command=self.add_scripts)
        b.grid(row=0, column=0, padx=(0, 5), pady=2)
        self.btn_script_enable = tk.Button(btns, text="Disable", width=14, command=self.toggle_script_enabled)
        self.btn_script_enable.grid(row=0, column=1, padx=(0, 5), pady=2)
        self.btn_script_remove = tk.Button(btns, text="Remove", width=14, command=self.remove_script)
        self.btn_script_remove.grid(row=0, column=2, pady=2)
        self.script_items = []

    def refresh_scripts(self, select=None):
        if not hasattr(self, "script_tree"):
            return
        self.script_items = list_user_scripts(self.base_path)
        self.script_tree.delete(*self.script_tree.get_children())
        for i, it in enumerate(self.script_items):
            if it["missing"]:
                state, tag = "Missing file", "missing"
            elif it["disabled"]:
                state, tag = "Disabled", "disabled"
            else:
                state, tag = "Enabled", ""
            iid = self.script_tree.insert("", tk.END, iid=str(i), values=(it["name"], state), tags=(tag,) if tag else ())
            if select and script_key(it["name"]) == script_key(select):
                self.script_tree.selection_set(iid)
                self.script_tree.see(iid)
        live = sum(1 for it in self.script_items if it["auto"] and not it["missing"])
        self.nb.tab(self.tabs["scripts"].outer, text=f"Scripts ({live})" if self.script_items else "Scripts")
        self.update_script_buttons()

    def selected_script(self):
        sel = self.script_tree.selection()
        return self.script_items[int(sel[0])] if sel and int(sel[0]) < len(self.script_items) else None

    def update_script_buttons(self):
        it = self.selected_script()
        state = lambda on: tk.NORMAL if on else tk.DISABLED
        self.btn_script_enable.config(state=state(it and not it["missing"]),
                                      text="Disable" if it and it["auto"] else "Enable")
        self.btn_script_remove.config(state=state(it))

    def script_action(self, fn, done_msg, select=None):
        try:
            fn()
        except Exception as e:
            messagebox.showerror("Scripts", str(e), parent=self.root)
            self.refresh_scripts(select)
            return False
        self.refresh_scripts(select)
        self.show_status(done_msg, "green")
        return True

    def add_scripts(self):
        files = filedialog.askopenfilenames(parent=self.root, title="Add scripts", filetypes=[("Lua scripts", "*.lua")])
        added = []
        for src in files:
            src = os.path.abspath(src)
            base = os.path.abspath(self.base_path)
            if os.path.normcase(src).startswith(os.path.normcase(base) + os.sep):
                name = os.path.relpath(src, base)[:-4].replace("\\", "/")
            else:
                dest_dir = os.path.join(base, SCRIPT_DIR)
                dest = os.path.join(dest_dir, os.path.basename(src))
                name = f"{SCRIPT_DIR}/{os.path.basename(src)[:-4]}"
                if os.path.exists(dest) and not messagebox.askyesno(
                        "Add scripts", f"{name}.lua is already in the avatar. Replace it?", parent=self.root):
                    continue
                os.makedirs(dest_dir, exist_ok=True)
                shutil.copy2(src, dest)
                old = dest[:-4] + DISABLED_EXT
                if os.path.exists(old):
                    os.remove(old)
            if is_template_script(name):
                messagebox.showwarning("Add scripts", f"{name} is one of the template's scripts, so it's managed by the setup.", parent=self.root)
                continue
            set_auto_script(self.base_path, name, True)
            added.append(name)
        if added:
            self.refresh_scripts(added[-1])
            self.show_status(f"Added {', '.join(n.split('/')[-1] for n in added)}.", "green")

    def on_script_click(self, e):
        row = self.script_tree.identify_row(e.y)
        last_row, last_time = self.script_click
        if row and row == last_row and e.time - last_time <= 500:
            self.script_click = (None, 0)
            self.script_tree.selection_set(row)
            self.toggle_script_enabled()
            return "break"
        self.script_click = (row, e.time)

    def toggle_script_enabled(self):
        it = self.selected_script()
        if not it or it["missing"]:
            return
        path = it["path"]

        def enable():
            if it["disabled"]:
                target = path[:-len(DISABLED_EXT)] + ".lua"
                if os.path.exists(target):
                    raise RuntimeError(f"{os.path.basename(target)} already exists next to it.")
                os.rename(path, target)
            set_auto_script(self.base_path, it["name"], True)

        def disable():
            target = path[:-4] + DISABLED_EXT
            if os.path.exists(target):
                os.remove(target)
            os.rename(path, target)
            set_auto_script(self.base_path, it["name"], False)

        if it["auto"]:
            self.script_action(disable, f"{it['name']} disabled.", it["name"])
        else:
            self.script_action(enable, f"{it['name']} enabled.", it["name"])

    def remove_script(self):
        it = self.selected_script()
        if not it:
            return
        if it["missing"]:
            msg = f"Remove {it['name']} from autoScripts? (Its file is already gone.)"
        else:
            msg = f"Delete {os.path.basename(it['path'])}?\n\nThis can't be undone. (Disable keeps the file instead.)"
        if not messagebox.askyesno("Remove script", msg, parent=self.root):
            return

        def remove():
            if it["path"]:
                os.remove(it["path"])
            set_auto_script(self.base_path, it["name"], False)
        self.script_action(remove, f"Removed {it['name']}.")

    def build_backups_tab(self, page):
        f = tk.Frame(page)
        f.pack(fill=tk.BOTH, expand=True)
        sb = tk.Scrollbar(f, orient=tk.VERTICAL)
        self.backup_list = tk.Listbox(f, height=7, width=46, activestyle="none", yscrollcommand=sb.set, exportselection=False)
        sb.config(command=self.backup_list.yview)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.backup_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.backup_list.bind("<<ListboxSelect>>", lambda e: self.update_backup_buttons())
        self.backup_list.bind("<Double-Button-1>", lambda e: self.restore_selected_backup())
        btns = tk.Frame(page)
        btns.pack(anchor="w", pady=(8, 0))
        self.btn_restore = tk.Button(btns, text="Restore", width=12, command=self.restore_selected_backup)
        self.btn_restore.pack(side=tk.LEFT, padx=(0, 5))
        self.btn_delete = tk.Button(btns, text="Delete", width=12, command=self.delete_selected_backup)
        self.btn_delete.pack(side=tk.LEFT, padx=(0, 5))
        self.backup_list.bind("<Delete>", lambda e: self.delete_selected_backup())
        self.backup_items = []

    def build_bottom(self, bar):
        ttk.Separator(bar).pack(fill=tk.X, pady=(0, 6))
        row = tk.Frame(bar)
        row.pack(fill=tk.X)
        self.run_btn = tk.Button(row, text="Run Setup", width=14, font=("Segoe UI", 9, "bold"), command=self.run_setup)
        self.run_btn.pack(side=tk.LEFT)
        Tooltip(self.run_btn, "Ctrl+Enter")
        self.undo_btn = tk.Button(row, text="Undo Last Run", width=14, state=tk.DISABLED, command=self.undo_last_run)
        self.undo_btn.pack(side=tk.LEFT, padx=(6, 0))
        Tooltip(self.undo_btn, "Restores the .bbmodel from before the last run.", allow_disabled=True)
        self.details_btn = tk.Button(row, text="Show details", relief=tk.FLAT, fg="#0066cc", cursor="hand2", command=self.toggle_report)
        self.status_label = tk.Label(row, text="", fg="green", wraplength=200, justify=tk.LEFT, anchor="w")
        self.status_label.pack(side=tk.LEFT, padx=(10, 0), fill=tk.X, expand=True)
        self.report_frame = tk.LabelFrame(bar, text="Last run", font=("Segoe UI", 9, "bold"), padx=8, pady=4)
        self.report_lbl = tk.Label(self.report_frame, text="", justify=tk.LEFT, anchor="w", wraplength=380)
        self.report_lbl.pack(fill=tk.X)
        self.report_open = False

    def toggle_report(self, show=None):
        self.report_open = (not self.report_open) if show is None else show
        if self.report_open:
            self.report_frame.pack(fill=tk.X, pady=(6, 0))
        else:
            self.report_frame.pack_forget()
        self.details_btn.config(text="Hide details" if self.report_open else "Show details")

    def update_window_minsize(self):
        if self._sized:
            self.root.minsize(*self.min_size)
            return
        self._sized = True
        self.root.update_idletasks()
        max_w = self.root.winfo_screenwidth() - 80
        max_h = self.root.winfo_screenheight() - 120
        for sf in self.tabs.values():
            sf.fit(max_w, max_h)
        self.root.update_idletasks()
        w = min(max(self.root.winfo_reqwidth(), 440), max_w)
        h = min(self.root.winfo_reqheight(), max_h)
        self.min_size = (max(w, MIN_WINDOW_W), max(h, MIN_WINDOW_H))
        self.root.minsize(*self.min_size)
        self.root.geometry(f"{w}x{h}")

    def open_and_wait(self, opener):
        before = set(self.root.winfo_children())
        opener()
        for w in set(self.root.winfo_children()) - before:
            if isinstance(w, tk.Toplevel):
                self.root.wait_window(w)
        self.update_lists_summary()

    def on_tab_changed(self):
        if "scripts" in self.tabs and str(self.nb.select()) == str(self.tabs["scripts"].outer):
            self.refresh_scripts()
        if "backups" in self.tabs and str(self.nb.select()) == str(self.tabs["backups"].outer):
            self.refresh_backups()

    def validate_numbers(self):
        ok = True
        for var, entry in getattr(self, "number_entries", {}).items():
            try:
                float(getattr(self, var).get())
                good = True
            except ValueError:
                good = False
            ok &= good
            entry.config(bg=OK_BG if good else BAD_BG)
        return ok

    def on_fix_changed(self):
        on = sum(v.get() for v in self.fixes_vars.values())
        self.nb.tab(self.tabs["fixes"].outer, text=f"Fixes ({on}/{len(self.fixes_vars)})")
        if not self._preset_busy:
            match = next((n for n, rule in FIX_PRESETS.items() if all(v.get() == rule(k) for k, v in self.fixes_vars.items())), "Custom")
            self.fix_preset_var.set(match)

    def apply_fix_preset(self):
        rule = FIX_PRESETS.get(self.fix_preset_var.get())
        if not rule:
            return
        self._preset_busy = True
        for k, v in self.fixes_vars.items():
            v.set(rule(k))
        self._preset_busy = False
        self.on_fix_changed()

    def update_bake_state(self):
        on = self.bake_math_var.get()
        for w in self.bake_widgets:
            w.config(state=tk.NORMAL if on else tk.DISABLED)
        self.bake_interp_cb.config(state="readonly" if on else tk.DISABLED)

    def select_cry(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("OGG Audio Files", "*.ogg")])
        if path:
            self.cryfile_var.set(path)
            self.show_status(f"Custom cry selected ({os.path.basename(path)})!", "green")

    def update_lists_summary(self):
        if self.model_only:
            return
        n = len(self.anim_textures_data)
        if str(self.btn_anim_tex.cget("state")) == "disabled":
            self.anim_tex_summary.config(text="Not available with the old kcin2001 template.", fg="gray")
        else:
            names = ", ".join(i.get("animtexname") or i.get("part", "?") for i in self.anim_textures_data[:4])
            self.anim_tex_summary.config(text=f"{n} set up" + (f": {names}" + ("..." if n > 4 else "") if n else ""), fg="black")
        q = len(self.quirks_data)
        names = ", ".join(str(i.get("name", "?")) for i in self.quirks_data[:4])
        self.quirks_summary.config(text=f"{q} set up" + (f": {names}" + ("..." if q > 4 else "") if q else ""))

    def update_model_summary(self):
        for w in self.hints_frame.winfo_children():
            w.destroy()
        self.hints_frame.config(height=1)
        model = self.model_var.get()
        if not model:
            self.summary_lbl.config(text="No model selected.")
            return
        info = analyze_model(os.path.join(self.base_path, model))
        if not info["ok"]:
            self.summary_lbl.config(text=f"Couldn't read this model: {info.get('error', '')}", fg="red")
            return
        fmt = format_name(info["format"])
        self.summary_lbl.config(fg="#444", text=(
            f"{fmt} model | {info['size_kb']:.0f} KB | {info['elements']} cubes | {info['textures']} textures\n"
            f"{info['animations']} animations | {info['math_keyframes']} math keyframes"))
        hints = []
        if info["format"] not in ("free", "generic"):
            hints.append("Bedrock model: keep 'Convert to Generic' on in Fixes.")
        if info["math_keyframes"]:
            if info["slow_time"] and not self.fixes_vars["optimize_math_expr"].get():
                hints.append("Math animations found: 'Optimize Math Animations' (Fixes) would make them cheaper.")
            hints.append(f"If you get 'resource limits' errors, try Animation Baking ({'Baking' if self.model_only else 'Animations'} tab).")
        for h in hints:
            ttk.Label(self.hints_frame, text="- " + h, style="Hint.TLabel", wraplength=360, justify=tk.LEFT).pack(anchor="w")

    def load_posers(self):
        if not self.model_only:
            super().load_posers()

    def refresh_models(self):
        if self.model_only:
            self.on_model_select()
            return
        current = self.model_var.get()
        if not hasattr(self, "summary_lbl") or not current:
            super().refresh_models()
            return
        models = [f for f in os.listdir(self.base_path) if f.endswith(".bbmodel") and f.lower() != "portrait.bbmodel"]
        self.model_cb["values"] = models
        if current not in models:
            super().refresh_models()
            return
        self.update_model_summary()
        self.update_lists_summary()
        self.update_portrait_ui_state()
        self.refresh_backups()
        self.refresh_scripts()

    def on_model_select(self, event=None):
        if self.model_only:
            path = os.path.join(self.base_path, self.model_var.get())
            folder = os.path.basename(os.path.dirname(path))
            self.model_path_lbl.config(text=f"{os.path.basename(path)}   (in {folder})")
            self.model_path_tip.text = path
            self.update_model_summary()
            return
        super().on_model_select(event)
        if hasattr(self, "summary_lbl"):
            self.update_model_summary()
            self.update_lists_summary()
            self.toggle_speed_fn()
            self.toggle_cry_fn()
            self.refresh_backups()
            self.refresh_scripts()

    def update_animated_textures_ui_state(self):
        super().update_animated_textures_ui_state()
        if hasattr(self, "anim_tex_summary"):
            self.update_lists_summary()

    def refresh_backups(self):
        if not hasattr(self, "backup_list"):
            return
        self.backup_items = list_backups(self.base_path)
        self.backup_list.delete(0, tk.END)
        for path, name, when in self.backup_items:
            self.backup_list.insert(tk.END, f"{name}  -  {when.strftime('%Y-%m-%d %H:%M:%S')}  ({os.path.getsize(path) / 1024:.0f} KB)")
        if not self.backup_items:
            self.backup_list.insert(tk.END, "No backups yet.")
        self.nb.tab(self.tabs["backups"].outer, text=f"Backups ({len(self.backup_items)})" if self.backup_items else "Backups")
        self.update_backup_buttons()

    def update_backup_buttons(self):
        ok = bool(self.backup_items and self.backup_list.curselection())
        self.btn_restore.config(state=tk.NORMAL if ok else tk.DISABLED)
        self.btn_delete.config(state=tk.NORMAL if ok else tk.DISABLED)

    def delete_selected_backup(self):
        sel = self.backup_list.curselection()
        if not self.backup_items or not sel:
            return
        path, name, when = self.backup_items[sel[0]]
        if not messagebox.askyesno("Delete backup", f"Delete the {name} backup from {when.strftime('%Y-%m-%d %H:%M:%S')}?\n\n"
                                   "This can't be undone.", parent=self.root):
            return
        try:
            os.remove(path)
        except OSError as e:
            messagebox.showerror("Delete backup", f"Could not delete this backup:\n{e}", parent=self.root)
            return
        if self.last_run_backup and os.path.normcase(self.last_run_backup[0]) == os.path.normcase(path):
            self.last_run_backup = None
            self.undo_btn.config(state=tk.DISABLED)
        self.refresh_backups()
        self.show_status("Backup deleted.", "green")

    def restore_selected_backup(self):
        sel = self.backup_list.curselection()
        if not self.backup_items or not sel:
            return
        path, name, when = self.backup_items[sel[0]]
        if not messagebox.askyesno("Restore backup", f"Replace {name} with the copy from {when.strftime('%Y-%m-%d %H:%M:%S')}?\n\n"
                                   "The current model will be overwritten and isn't backed up.", parent=self.root):
            return
        self.do_restore(path, name, f"Restored {name} from {when.strftime('%Y-%m-%d %H:%M')}.")

    def do_restore(self, path, name, message):
        try:
            restore_backup(self.base_path, path, name)
        except Exception as e:
            messagebox.showerror("Restore backup", f"Could not restore this backup:\n{e}", parent=self.root)
            return False
        self.last_run_backup = None
        self.undo_btn.config(state=tk.DISABLED)
        if self.model_var.get() == name:
            self.on_model_select()
        self.refresh_backups()
        self.show_status(message, "green")
        return True

    def undo_last_run(self):
        if not self.last_run_backup:
            return
        path, name = self.last_run_backup
        if not os.path.exists(path):
            messagebox.showerror("Undo", "That run's backup isn't there any more.", parent=self.root)
            return
        if messagebox.askyesno("Undo last run", f"Put {name} back the way it was before the last run?", parent=self.root):
            if self.do_restore(path, name, f"Undid the last run on {name}."):
                self.report_lbl.config(text=self.report_lbl.cget("text") + "\n(undone)")

    def run_setup(self):
        if not self.validate_numbers():
            self.nb.select(self.tabs["look"].outer if any(
                self.number_entries[v].cget("bg") == BAD_BG for v in NUMBER_FIELDS if v != "movespeed_var") else self.tabs["anim"].outer)
            self.show_status("Some numbers aren't valid (marked in red).", "red")
            return
        model = self.model_var.get()
        model_path = os.path.join(self.base_path, model) if model else ""
        before = analyze_model(model_path) if model_path else {"ok": False}
        backups_before = {p for p, _, _ in list_backups(self.base_path, model)} if model else set()

        self.run_btn.config(state=tk.DISABLED)
        self.root.config(cursor="watch")
        self.status_label.config(text="Working...", fg="black")
        self.root.update()
        try:
            if self.model_only:
                self.run_model_fixes()
            else:
                super().run_setup()
        finally:
            self.run_btn.config(state=tk.NORMAL)
            self.root.config(cursor="")

        failed = self.status_label.cget("fg") == "red"
        after = analyze_model(model_path) if model_path else {"ok": False}
        new_backups = [b for b in list_backups(self.base_path, model) if b[0] not in backups_before] if model else []
        self.last_run_backup = (new_backups[0][0], model) if new_backups and not failed else None
        self.undo_btn.config(state=tk.NORMAL if self.last_run_backup else tk.DISABLED)
        self.show_report(before, after, failed, bool(new_backups))
        self.refresh_backups()
        if not failed:
            self.update_model_summary()

    def run_model_fixes(self):
        model = self.model_var.get()
        if not model or not os.path.isfile(os.path.join(self.base_path, model)):
            self.show_status("Error: the .bbmodel isn't there any more.", "red")
            return
        try:
            self.process_model(model, add_cry=False)
        except Exception as e:
            self.show_status(f"Error: {e}", "red")
            return
        self.show_status("Model fixed!", "green")

    def show_report(self, before, after, failed, backed_up):
        lines = []
        if failed:
            lines.append("The setup stopped: " + self.status_label.cget("text"))
        elif before.get("ok") and after.get("ok"):
            if before["text"] == after["text"]:
                lines.append("Model was already up to date: the .bbmodel didn't change.")
            else:
                if before["format"] != after["format"]:
                    lines.append(f"Format: {format_name(before['format'])} -> {format_name(after['format'])}")
                if before["textures"] != after["textures"]:
                    lines.append(f"Textures: {before['textures']} -> {after['textures']}")
                if before["animations"] != after["animations"]:
                    lines.append(f"Animations: {before['animations']} -> {after['animations']}")
                if before["math_keyframes"] != after["math_keyframes"] or before["keyframes"] != after["keyframes"]:
                    lines.append(f"Keyframes: {before['keyframes']} -> {after['keyframes']} "
                                 f"(math: {before['math_keyframes']} -> {after['math_keyframes']})")
                if after["optimized"] > before["optimized"]:
                    lines.append(f"Optimized math: {after['optimized'] - before['optimized']} expressions")
                changed = [f"{n} {before['lengths'][n]}s -> {l}s" for n, l in after["lengths"].items()
                           if n in before["lengths"] and abs(float(before["lengths"][n] or 0) - float(l or 0)) > 1e-6]
                if changed:
                    lines.append("Loop lengths: " + ", ".join(changed[:4]) + (f" (+{len(changed) - 4} more)" if len(changed) > 4 else ""))
                lines.append(f"Size: {before['size_kb']:.0f} KB -> {after['size_kb']:.0f} KB")
                if backed_up:
                    lines.append("Old model backed up (Undo Last Run puts it back).")
            if not self.model_only:
                lines.append("avatar.json and config.lua updated.")
        else:
            lines.append(self.status_label.cget("text") or "Done.")
        self.report_lbl.config(text="\n".join(lines), fg="red" if failed else "black")
        if not self.details_btn.winfo_ismapped():
            self.details_btn.pack(side=tk.RIGHT, before=self.status_label)


if __name__ == "__main__":
    root = tk.Tk()
    arg = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].lower().endswith(".bbmodel") and os.path.isfile(sys.argv[1]) else None
    app = AvatarBuilderAppV2(root, model_file=arg)
    try:
        if root.winfo_exists():
            root.mainloop()
    except tk.TclError:
        pass
