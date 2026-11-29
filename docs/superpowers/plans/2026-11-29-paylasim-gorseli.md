# Paylaşım Görseli ve İkon Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** WhatsApp'ta görselli önizleme (og:image) ve sayfa ikonu.

**Architecture:** Kart ve ikonun HTML kaynağından headless Chrome ile bir kez PNG üretilip `krallar/static/`'e commit edilir; `main` her çalıştırmada bunları `site/`'a kopyalar; `render` `<head>`'e Open Graph ve ikon etiketlerini yazar.

**Tech Stack:** Python 3.12, pytest; görsel üretimi için yerel Google Chrome (yalnız geliştirici makinesinde, CI'da değil).

**Spec:** `docs/superpowers/specs/2026-11-29-paylasim-gorseli-design.md`

## Global Constraints

- Kart: `#12161C` zemin, küçük "TFF Fantezi Lig" (Barlow Condensed 600, `#B9C0CA`), "Krallar Ligi" (Barlow Condensed 700, beyaz), sağda `#0B6E4F` kutuda beyaz taç; başka metin ve takım adı yok.
- İkon: `#0B6E4F` yuvarlatılmış kutu, beyaz taç (kartla aynı taç yolu).
- og:image PNG, 1200×630, <300 KB; mutlak adres `https://altanpazarli.github.io/krallar/og.png`.
- og:title "Krallar Ligi", og:description "TFF Fantezi Lig".
- Yeni Python bağımlılığı yok.

## Review Focus

- `site/` klasörü yokken (temiz checkout) kopyalama çalışmalı → Task 2 testi.
- Görsel dosyası boyutu/biçimi bozuk commit edilmemeli → Task 1 testi (PNG başlığından ölçü).
- og:image göreli değil mutlak olmalı (WhatsApp göreli adresi çözmez) → Task 2 testi.

---

### Task 1: Görseller

**Files:**
- Create: `krallar/static/src/og.html`, `krallar/static/src/icon.html`, `krallar/static/src/build.sh`
- Create: `krallar/static/og.png`, `apple-touch-icon.png`, `favicon-32.png`, `favicon.svg`
- Test: `tests/test_krallar.py`

**Interfaces:**
- Produces: `krallar/static/` içinde yukarıdaki dört dosya; `STATIC_FILES = ("og.png", "apple-touch-icon.png", "favicon-32.png", "favicon.svg")` (`krallar/render.py`'de, Task 2 kullanır).

- [ ] **Step 1: Test** `test_static_images_have_expected_sizes`: PNG başlığından (`struct`, bayt 16-24) `og.png` == (1200, 630) ve boyutu < 300_000; `apple-touch-icon.png` == (180, 180); `favicon-32.png` == (32, 32); `favicon.svg` `<svg` ile başlar.
- [ ] **Step 2: Çalıştır** `uv run pytest -q -k static_images` → FAIL (dosya yok).
- [ ] **Step 3: Kaynaklar ve üretim.** `og.html` (1200×630) ve `icon.html` (180×180; `?s=32` gibi parametre yerine iki ayrı pencere boyutuyla ölçeklenen tek SVG) tuvaldeki A kartı ve 1 numaralı ikonla aynı; `build.sh` Chrome headless `--screenshot --window-size` ile PNG'leri üretir; `favicon.svg` taç + kutu SVG'si.
- [ ] **Step 4: Çalıştır** `uv run pytest -q` → PASS; PNG'lere gözle bak.
- [ ] **Step 5: Commit** `Paylaşım görseli ve ikon dosyaları`

### Task 2: Kopyalama ve `<head>` etiketleri

**Files:**
- Modify: `krallar/render.py` (`SITE_URL`, `STATIC_FILES`, head), `krallar/__main__.py` (`copy_static(site_dir: Path) -> None`)
- Modify: `README.md`, `CLAUDE.md`
- Test: `tests/test_krallar.py`

**Interfaces:**
- Consumes: `STATIC_FILES` (Task 1).
- Produces: `copy_static(site_dir: Path) -> None` (klasörü oluşturur, dosyaları kopyalar).

- [ ] **Step 1: Testler**
  - `test_head_has_open_graph_and_icons`: html'de `<meta property="og:image" content="https://altanpazarli.github.io/krallar/og.png">`, `og:title` "Krallar Ligi", `og:description` "TFF Fantezi Lig", `og:image:width` 1200, `twitter:card` `summary_large_image`, `rel="icon"` (svg ve png), `rel="apple-touch-icon"`.
  - `test_copy_static_creates_site_dir_and_copies_images`: `tmp_path / "site"` yokken `copy_static` → dört dosya var ve kaynakla aynı bayt.
- [ ] **Step 2: Çalıştır** `uv run pytest -q -k "open_graph or copy_static"` → FAIL.
- [ ] **Step 3: Uygula**; `main`'de sayfa yazılmadan önce `copy_static(SITE_PATH.parent)`.
- [ ] **Step 4: Çalıştır** `uv run pytest -q` → PASS; `uv run python -m krallar` → `site/` içinde görseller; sonra `git checkout data site` ve yeni görselleri `git clean`'le değil elle sil (`site/og.png` vb.).
- [ ] **Step 5: README/CLAUDE.md** — görseli yeniden üretme (`krallar/static/src/build.sh`), WhatsApp önbelleği.
- [ ] **Step 6: Commit** `Sayfaya paylaşım önizlemesi ve ikon`
