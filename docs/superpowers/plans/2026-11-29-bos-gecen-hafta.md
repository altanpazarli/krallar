# Boş Geçen Hafta Rozeti Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sıralama sayfasında her takımın MH3+ bitmiş haftalarda kaç hafta "boş geçtiğini" (aynı kadro + 0 Nostradamus puanı + joker yok) rozetle göstermek.

**Architecture:** `update_cache` her hafta girdisine `nostradamusPoints` ve kadro imzası (`squad`) ekler; bu alanları olmayan eski bitmiş girdiler bir kez yeniden çekilir. `compute.idle_weeks` ağsız olarak boş haftaları bulur; `render` rozet, telefon metni ve lejant üretir.

**Tech Stack:** Python 3.12, uv, pytest; mevcut `krallar` paketi.

**Spec:** `docs/superpowers/specs/2026-11-29-bos-gecen-hafta-design.md`

## Global Constraints

- Sayfa metinleri ve log mesajları Türkçe; commit mesajları Türkçe (kısa başlık).
- `tests/fixtures/` anonim kalır; gerçek takım/kullanıcı adı ekleme.
- Sayım MH3'ten (`EXCLUDED_UNTIL_GW + 1`) başlar; MH3, MH2 ile karşılaştırılır.
- Yalnız bitmiş (`final`) haftalar işaretlenir; devam eden hafta asla.
- Günlük ek istek yok; tek seferlik yeniden çekme yalnız `squad` anahtarı olmayan bitmiş, `None` olmayan girdiler için.
- Puan ve sıralama değişmez (yaptırım yok).
- Commit'ler yerel; push kullanıcı isteyince.

## Review Focus

- Önceki haftada girdisi `None` olan (sonradan katılan) takım o hafta işaretlenmemeli → Task 2 testi.
- Bitmiş haftada `teamBreakdown` gelmezse (`squad` null) işaret yok; ama bu girdi her çalıştırmada yeniden çekilmemeli (anahtar var, değer null) → Task 1 testi.
- Sadece kaptanı ya da yardımcı kaptanı değişen takım işaretlenmemeli; yalnız otomatik yedek farkı olan takım işaretlenmeli → Task 2 testleri.
- Son hafta devam ederken koyu/soluk kararı son **bitmiş** haftaya göre verilmeli → Task 3 testi.
- Eski cache girdileri (alanlar yok) sayfayı kırmamalı; idle hesabı onları "bilinmiyor" sayar → Task 2 testi.

---

### Task 1: Cache'e Nostradamus puanı ve kadro imzası

**Files:**
- Modify: `krallar/__main__.py:73-103` (`update_cache`)
- Test: `tests/test_krallar.py` (`FakeClient`, `test_week_in_progress_is_not_cached_and_is_refetched` güncellenir; yeni testler)

**Interfaces:**
- Produces: cache girdisi `{"totalPoints": int, "chipCode": str|None, "nostradamusPoints": int|None, "squad": dict|None}`; `squad` = `{"players": sıralı playerId listesi (teamBreakdown.players), "captain": captainPlayerId, "vice": viceCaptainPlayerId}`, `teamBreakdown` yoksa `None`. İlk 11/yedek ve slotOrder alınmaz (otomatik yedek değişikliği onları değiştiriyor).

- [ ] **Step 1: Testleri yaz**
  - `FakeClient.get_history` yanıtına `"nostradamusPoints": 0` ve `teamBreakdown.players: []` ekle.
  - Mevcut `test_week_in_progress_is_not_cached_and_is_refetched`'teki cache girdilerine `"nostradamusPoints": 0, "squad": []` ekle (yoksa yeni göç kuralı MH1'i de çeker ve `calls` beklentisi bozulur).
  - `test_cache_entry_has_nostradamus_points_and_squad_signature`: players `[{playerId:9},{playerId:5}]`, `captainPlayerId: 5`, `viceCaptainPlayerId: 9`, `nostradamusPoints: 4` → `cache["1"]["1"] == {"totalPoints":..,"chipCode":None,"nostradamusPoints":4,"squad":{"players":[5,9],"captain":5,"vice":9}}`.
  - `test_old_final_entry_without_squad_is_refetched_once`: cache `{"1":{"1":{"totalPoints":40,"chipCode":None}, "2":None}}`, final `{1,2}` → `client.calls == [(1,1)]` (None girdi yeniden çekilmez); ikinci `update_cache` çağrısında `calls` artmaz.
  - `test_final_entry_without_breakdown_keeps_null_squad_and_is_not_refetched`: history `teamBreakdown`'suz döner → `squad is None`; ikinci çağrıda yeniden çekilmez.

- [ ] **Step 2: Çalıştır, düştüğünü gör**
  Run: `uv run pytest -q tests/test_krallar.py -k "squad or refetched"`  Expected: FAIL

- [ ] **Step 3: `update_cache`'i değiştir**
  Atlama koşulu: `gw in final and key in weeks and (weeks[key] is None or "squad" in weeks[key])`. Girdiye iki alanı ekle; imzayı küçük bir yardımcıda (`_squad_signature(data: dict) -> dict | None`) üret.

- [ ] **Step 4: Tüm testler**
  Run: `uv run pytest -q`  Expected: hepsi PASS

- [ ] **Step 5: Commit**
  `git commit -m "Cache: haftalık Nostradamus puanı ve kadro imzası"`

### Task 2: `idle_weeks` hesabı

**Files:**
- Modify: `krallar/compute.py`
- Test: `tests/test_krallar.py`

**Interfaces:**
- Consumes: Task 1 cache girdisi.
- Produces: `idle_weeks(weeks: dict, final: set[int]) -> dict[int, list[int]]` — anahtar takım id (int), değer artan sıralı boş haftalar; boş haftası olmayan takım sözlükte yok.

Kural (gw ∈ final, gw ≥ `EXCLUDED_UNTIL_GW + 1`): girdi ve önceki hafta girdisi `None` değil; ikisinin de `squad`'ı `None` değil ve eşit; `nostradamusPoints == 0`; `chipCode` boş. Alan eksikse (eski girdi) hafta boş sayılmaz.

- [ ] **Step 1: Testleri yaz** (`_entry(squad, nostra=0, chip=None)` yardımcıyla)
  - `test_idle_week_needs_same_squad_zero_nostradamus_and_no_chip`: MH2..MH5 aynı kadro; MH3 nostra 0 → boş; MH4 nostra 2 → değil; MH5 chip `"chip.triplecaptain"` → değil. `== {1: [3]}`.
  - `test_idle_counting_starts_at_gw3_and_skips_unfinished_weeks`: MH1-MH2-MH3 aynı, hepsi 0; final `{1,2}` → `{}`; final `{1,2,3}` → `{1:[3]}`.
  - `test_changed_captain_or_vice_is_not_idle`: MH3 kadrosu MH2'den yalnız `captain` ya da `vice` farkıyla → `{}`.
  - `test_autosub_only_difference_is_still_idle`: aynı oyuncu/kaptan, history'de farklı isStarting (otomatik yedek) → boş sayılır (imza bunları içermez).
  - `test_late_joiner_and_old_entries_are_not_idle`: MH2 `None`, MH3 dolu → `{}`; `squad` anahtarı olmayan girdiler → `{}`.

- [ ] **Step 2: Çalıştır, düştüğünü gör**
  Run: `uv run pytest -q -k idle`  Expected: FAIL (ImportError)

- [ ] **Step 3: `idle_weeks`'i yaz**

- [ ] **Step 4: Çalıştır**
  Run: `uv run pytest -q`  Expected: PASS

- [ ] **Step 5: Commit**
  `git commit -m "Boş geçen haftaları hesapla"`

### Task 3: Rozet, lejant, bağlama ve dokümantasyon

**Files:**
- Modify: `krallar/render.py` (CSS, `render` imzası, kart, tablo, lejant)
- Modify: `krallar/__main__.py:main` (hesap + render'a geçirme + log satırı)
- Modify: `README.md`, `CLAUDE.md` ("Kararlar ve dikkat edilecekler"e madde)
- Test: `tests/test_krallar.py`

**Interfaces:**
- Consumes: `idle_weeks(weeks, final)` (Task 2).
- Produces: `render(..., idle: dict[int, list[int]] | None = None, last_final_gw: int | None = None)`.

Görünüm: rozet `<span class="b idle" title="Boş geçen haftalar: MH9, MH11, MH12">{ZZ_ICON}3</span>` (`ZZ_ICON`: tasarım tuvalindeki satır içi "zz" SVG, emoji değil)`; `last_final_gw` listede yoksa sınıf `b idle past` (soluk). Kartta takım adının altında `<div class="muted idlew">Boş geçen: MH9, MH11, MH12</div>`; tabloda rozet takım adı hücresinde, adın yanında. Renkler: koyu `#12161C` zemin / beyaz yazı; soluk `#E4E6EA` / `#5A6270`. Lejant: "Boş geçen hafta" başlıklı ayrı `section.legend`, iki örnek rozet ("3 hafta boş geçti, son biten hafta da boş", "1 hafta boş geçti, sonra geri döndü") ve şu metin:
"Kadro önceki haftayla aynı (aynı 15 oyuncu, aynı kaptan ve yardımcı kaptan), Nostradamus puanı 0 ve joker açılmamışsa hafta boş geçmiş sayılır. Başka takımların tahminleri görünmediği için tahmin yapılmadığı 0 puandan anlaşılır. MH3'ten itibaren, yalnız bitmiş haftalar sayılır."

- [ ] **Step 1: Testleri yaz**
  - `test_idle_badge_dark_when_last_final_week_is_idle_and_pale_otherwise`: `idle={1:[9,11,12], 2:[5]}`, `last_final_gw=12` → html'de `class="b idle"` + `title="Boş geçen haftalar: MH9, MH11, MH12"`; takım 2 için `class="b idle past"`; kartta `Boş geçen: MH9, MH11, MH12`.
  - `test_no_idle_badge_without_idle_weeks`: `idle={}` → `"b idle"` yok; lejant metni ("Başka takımların tahminleri görünmediği") yine var.
  - `test_idle_dark_state_uses_last_final_week_while_week_in_progress`: `in_progress=True`, `gameweek=13`, `last_final_gw=12`, `idle={1:[12]}` → koyu.

- [ ] **Step 2: Çalıştır, düştüğünü gör**
  Run: `uv run pytest -q -k "idle_badge or idle_dark or no_idle"`  Expected: FAIL

- [ ] **Step 3: `render`'ı genişlet**; **`main`'de** `idle = idle_weeks(weeks, final)`, `last_final_gw = max((g for g in final if g <= latest_gw), default=None)`, render'a geçir; her boş takım için log: `Boş geçen haftalar: {takım adı}: MH..`.

- [ ] **Step 4: Testler + yerel çalıştırma**
  Run: `uv run pytest -q` → PASS. Run: `uv run python -m krallar` → ilk çalıştırmada eski haftalar yeniden çekilir (~220 istek), `site/index.html` rozetleri ve lejantı içerir; tarayıcıda telefon ve geniş ekran görünümünü kontrol et. Üretilen `data/` ve `site/`'ı commit etme (bot üretir); `git checkout data site`.

- [ ] **Step 5: README ve CLAUDE.md** — tanım, neden tahmin yerine puan kullanıldığı (başkalarının tahminleri API'de yok), tek seferlik yeniden çekme.

- [ ] **Step 6: Commit**
  `git commit -m "Sayfada boş geçen hafta rozeti"`
