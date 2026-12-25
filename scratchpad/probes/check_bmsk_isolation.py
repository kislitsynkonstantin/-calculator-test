"""Offline preflight for BMSK Pages builds. Never log key values or contact Supabase."""
import argparse
import base64
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
BUCKETS = {"avatars", "preset-chat", "preset-photos"}


def literal(source, name):
    matches = re.findall(r"^\s*const\s+" + re.escape(name) + r"""\s*=\s*['"]([^'"\n]+)['"]\s*;""", source, re.M)
    if len(matches) != 1:
        raise ValueError("нет однозначной константы конфигурации")
    return matches[0]


def inspect(source):
    url = literal(source, "_SB_URL")
    key = literal(source, "_SB_KEY")
    host = re.fullmatch(r"https://([a-z0-9]{20})\.supabase\.co", url)
    if not host:
        raise ValueError("неизвестный формат URL проекта")
    if re.findall(r"\bcreateClient\s*\(", source) != ["createClient("] or not re.search(
            r"const\s+_sb\s*=\s*supabase\.createClient\(_SB_URL,\s*_SB_KEY,", source):
        raise ValueError("проверь инициализацию клиента")
    if set(re.findall(r"\b[\w-]{1,63}\.supabase\.co\b", source.lower())) != {host[1] + ".supabase.co"}:
        raise ValueError("обнаружен другой адрес Supabase")
    # A relative path in the avatar origin guard is not a second endpoint.
    guard = "фото.startsWith(_SB_URL+'/storage/v1/object/public/avatars/')"
    if re.search(r"/storage/v1\b", source.replace(guard, ""), re.I):
        raise ValueError("прямой адрес Storage требует проверки")
    try:
        _, payload, _ = key.split(".")
        claims = json.loads(base64.urlsafe_b64decode(payload + "==="))
    except (ValueError, UnicodeError):
        raise ValueError("ожидается публичный JWT с ref") from None
    if not isinstance(claims, dict) or claims.get("role") != "anon" or claims.get("ref") != host[1]:
        raise ValueError("роль ключа или ref не совпадает с проектом")
    uses = re.findall(r"\b(\w+)\.storage\s*\.from\(([^)]+)\)", source)
    if len(uses) != len(re.findall(r"\.storage\b", source)) or any(owner != "_sb" for owner, _ in uses):
        raise ValueError("неизвестный клиент Storage")
    buckets = {arg.strip("'") if re.fullmatch("'[a-z-]+'", arg) else literal(source, arg)
               for _, arg in uses}
    if buckets != BUCKETS:
        raise ValueError("изменился перечень корзин Storage")
    return url, key


def compare(test, prod, *, pages=False):
    a, b = inspect(test), inspect(prod)
    if pages and a == b:
        return "общий проект Supabase для тестового сайта"
    if a[0] == b[0]:
        raise ValueError("общий проект БД, Auth, Functions и Storage" +
                         (", одинаковый ключ" if a[1] == b[1] else ""))
    if a[1] == b[1]:
        raise ValueError("одинаковый ключ")
    return "разные адреса и ключи в локальных сборках"


def read(root, prefix):
    if (root / "CNAME").read_text().strip() != prefix + "calculator.baniamsk.ru":
        raise ValueError("проверь CNAME и порядок каталогов")
    return (root / "index.html").read_text(encoding="utf-8")


def self_test():
    def sample(ref):
        payload = base64.urlsafe_b64encode(json.dumps({"ref": ref, "role": "anon"}).encode()).decode()
        return f"""const _SB_URL = 'https://{ref}.supabase.co';
const _SB_KEY = 'demo.{payload}.fixture';
const _sb = supabase.createClient(_SB_URL, _SB_KEY, {{}});
""" + "".join(f"_sb.storage.from('{name}');" for name in sorted(BUCKETS))

    a, b = sample("a"*20), sample("b"*20)
    compare(a, b)
    assert compare(a, a, pages=True).startswith("общий")
    try:
        compare(a, a.replace("demo.", "different."), pages=True)
    except ValueError:
        pass
    else:
        raise AssertionError("разные ключи одного проекта")
    compare(a+"фото.startsWith(_SB_URL+'/storage/v1/object/public/avatars/')", b)
    for bad in (a+"фото.startsWith('/storage/v1/object/public/avatars/')", b, a.replace(literal(a, "_SB_KEY"), literal(b, "_SB_KEY")),
                a + literal(b, "_SB_URL") + "/storage/v1/object", a.replace("_sb.storage", "other.storage"),
                a.replace("avatars", "unknown"), a + "supabase.createClient(x,y)"):
        try:
            compare(bad, b)
        except ValueError:
            continue
        raise AssertionError("ошибочная конфигурация пропущена")
    print("OK: раздельные проекты и 7 отказов на фикстурах")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", type=Path, default=ROOT)
    parser.add_argument("--prod", type=Path, default=ROOT.parent / "calculator")
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--pages", action="store_true", help="Допускать совпадающую проверенную конфигурацию теста и боя")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    else:
        try:
            mode = compare(read(args.test, "test."), read(args.prod, ""), pages=args.pages)
        except (OSError, UnicodeError):
            sys.exit("СТОП: недоступны CNAME или index.html")
        except ValueError as error:
            sys.exit("СТОП: " + str(error))
        print("OK:", mode, "корзины:", ", ".join(sorted(BUCKETS)))
