# Krallar Ligi Sıralaması

TFF Fantezi Lig "Krallar" ligi (47061) için 1. ve 2. maç haftaları **hariç** sıralama ve
her takımın hangi hafta hangi jokeri kullandığını gösteren sayfa. Her gün 21:20 TSİ'de, Salı
günleri ayrıca 09:20 TSİ'de GitHub Actions ile güncellenir (GitHub zamanlanmış işleri geciktirebilir) ve GitHub Pages'te yayınlanır. Maç haftası
sürerken son haftanın puanı geçicidir; sayfada "MH.. devam ediyor" yazar.

**Puan** = her takımın kendi maç haftası geçmişinden MH3..son hafta puanlarının toplamı.

**Sıra değişimi** (▲/▼) = bir önceki maç haftasının sonundaki sıralamaya göre kaç sıra
yükselip düştüğü. Önceki sıra cache'teki haftalardan aynı kuralla (MH3+ toplam, eşitlikte o
haftanın puanı) hesaplanır; sitenin kendi sıra değişimi MH1-2'yi de saydığı için kullanılmaz.
MH3'te karşılaştırılacak hafta olmadığından gösterilmez.

## Kurulum

1. Repo → **Settings → Secrets and variables → Actions → New repository secret**:
   - `TFF_EMAIL`: tfffantezilig.com e-postası
   - `TFF_PASSWORD`: şifre
2. Repo → **Settings → Pages → Source: GitHub Actions**.
3. **Actions → "Sıralamayı güncelle" → Run workflow** ile ilk çalıştırmayı elle yap.

## Yerelde çalıştırma

```bash
uv sync
uv run pytest -q
TFF_EMAIL=... TFF_PASSWORD=... uv run python -m krallar   # site/index.html üretir
```

## Jokerler

Joker kodları `krallar/compute.py` içindeki `CHIPS` tablosunda (beşi de gerçek veride
doğrulandı). Log'da "bilinmeyen joker kodu" uyarısı çıkarsa tabloyu güncelleyin.

Takım haftaları `data/history-cache.json` içinde saklanır. Bir hafta ancak fikstürde bitti
olarak işaretlenip bütün puan ve bonusları eklendiğinde cache'e yazılır ve bir daha çekilmez;
devam eden haftanın puanları her çalıştırmada yeniden çekilir (hafta sürerken API `live: false`
ile yarım puan döndürüyor, bu yüzden `live` alanına güvenilmez).
Her çalıştırma takım başına sitedeki lig puanını, bizim puanı ve aradaki farkı log'a yazar.
Yerelde giriş bilgileri proje kökündeki `.env` dosyasından okunur (commit edilmez).

## Boş geçen hafta

Sayfa, oyuna katılmayan takımları gruba görünür kılmak için "boş geçen hafta" rozeti gösterir
(yaptırım yok, puan değişmez). MH3+ bitmiş bir hafta şu üçü birlikte tutuyorsa boş geçmiştir:
kadro önceki haftayla aynı (aynı 15 oyuncu, aynı kaptan ve yardımcı kaptan), Nostradamus puanı 0
ve joker açılmamış. Rozet sayıyı gösterir; son bitmiş hafta da boşsa koyu, takım geri döndüyse
soluktur. Başka takımların tahminleri API'de görünmediği için "tahmin yapmadı" bilgisi 0 puandan
çıkarılır. İlk 11 ve yedek sırası karşılaştırılmaz: `teamBreakdown` otomatik yedek değişikliklerinden
sonraki hali gösteriyor. Bunun için cache girdileri `nostradamusPoints` ve `squad` alanlarını tutar;
bu alanları olmayan eski bitmiş girdiler bir kez yeniden çekilir. Hafta sürerken, son bitmiş haftası
boş olan takımların devam eden haftası `gameweeks/{hafta}/score`'dan okunur (yalnız o takımlar için
ek istek); kadro/kaptan değişmişse ya da Nostradamus puanı varsa rozet hafta bitmeden soluklaşır.

## Paylaşım önizlemesi ve ikon

Sayfa `og:*` etiketleriyle WhatsApp'ta görselli önizleme verir (`og.png`, 1200×630) ve sekme/ana ekran
ikonu taşır. Görseller `krallar/static/` içinde commit edilidir ve her çalıştırmada `site/`'a kopyalanır.
Kaynaklar `krallar/static/src/` (HTML); değiştirince yerelde `sh krallar/static/src/build.sh` ile
Chrome'da yeniden üretin. WhatsApp önizlemeleri önbelleğe alır: daha önce paylaşılmış link bir süre
eski (görselsiz) görünebilir.
