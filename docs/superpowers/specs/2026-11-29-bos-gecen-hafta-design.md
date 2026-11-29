# Boş geçen hafta rozeti — kısa tasarım

## Amaç ve neden

Krallar Ligi'nde oyuna katılmayı bırakan takımları gruba görünür kılmak (güncel karar: yaptırım
yok, sadece görünürlük). Sıralama sayfasında her takımın kaç hafta "boş geçtiği" görünecek; bir
haftayı kaçırıp geri dönen haksız yere damgalanmayacak.

## Tanım: boş geçen hafta

MH3 ve sonrası, **bitmiş** (cache'e yazılan) bir hafta, şu üç koşulun hepsi tutuyorsa boş geçmiştir:

1. Kadro bir önceki haftayla **aynı**: aynı 15 oyuncu (`teamBreakdown.players` id kümesi), aynı
   `captainPlayerId` ve `viceCaptainPlayerId`. (Kaptanı değiştirmek de oyuna katılmaktır.) İlk 11 / yedek
   ve `slotOrder` karşılaştırılmaz: `teamBreakdown` otomatik yedek değişikliklerinden sonraki hali
   gösteriyor; gerçek veride (MH2-12) oyuna dokunmayan takımlar bu yüzden "değişmiş" görünüyordu.
2. `nostradamusPoints == 0`. Başka takımların tahminleri API'de görünmüyor; "tahmin yapmadı"
   bilgisinin yaklaşığı bu. (9 maçın hepsini bilememek nadir ama mümkün; kabul edilen risk.)
3. O hafta joker açılmamış (`chipCode` boş). *Benim kararım:* joker açmak katılım sayılır.

Önceki haftada kaydı olmayan takım (sonradan katılmış) o hafta işaretlenmez. MH3, MH2 ile karşılaştırılır.
Devam eden hafta asla işaretlenmez (hafta sürerken Nostradamus puanı geçici olarak 0 görünür).

## Sayfada (seçenek C)

- Takım satırında, joker rozetlerinin yanında **boş geçen hafta sayısı** rozeti (yalnız sayı > 0 ise).
- Son bitmiş hafta da boşsa rozet **koyu**, değilse **soluk** (geri dönmüş).
- Rozetin `title`'ı haftaları listeler: "Boş geçen haftalar: MH9, MH11, MH12".
  Telefonda hover yok: *benim kararım*, kartta rozetin altında küçük metinle haftalar yazılır.
- Sayfanın açıklama/lejant kısmına bir satır: rozetin ne demek olduğu (aynı kadro + 0 tahmin puanı).
- Görsel dil mevcut rozetlerle uyumlu (Barlow Condensed rakam, 12px kart; renk ve ikon uygulayıcının
  kararı, mevcut paletten).

```
 7  Takım X   612   [3K][TTS]  [zz 4]   ← koyu: son hafta da boş
 9  Takım Y   590   [3K]       [zz 2]   ← soluk: geri döndü
```

## Yaklaşımlar

1. **Mevcut cache'e alan eklemek (seçilen).** `history/{hafta}` yanıtında zaten olan
   `nostradamusPoints` ve kadro imzası cache girdisine eklenir; günlük ek istek yok.
2. Ayrı `data/activity-cache.json`: mevcut cache'e dokunmaz ama aynı haftaları ikinci döngüyle
   çeker, iki "bitmiş hafta" mantığı korunur. Çift iş.
3. Cache'siz her çalıştırmada çekmek: her gün ~220 istek. Elendi.

## Yapılacaklar (uygulayıcı için)

- `__main__.update_cache`: girdiye `nostradamusPoints` ve `squad` (
  `{players: sıralı playerId listesi, captain, vice}`) ekle.
  Bitmiş ama bu alanları olmayan eski girdiler bir kez yeniden çekilir (tek seferlik ~220 istek).
  `teamBreakdown` yoksa `squad` null; null kadro karşılaştırmada "aynı değil" sayılır.
- `compute.py`: saf fonksiyon, ör. `idle_weeks(weeks, final_gws) -> {teamId: [gw, ...]}`.
- `render.py`: rozet + telefon metni + lejant; `_badge_states` benzeri yapıya uy.
- Testler: tanımın üç koşulu, MH3 sınırı, devam eden hafta, sonradan katılan takım, eski cache
  girdisinin yeniden çekilmesi, render'da koyu/soluk. `tests/fixtures/` anonim kalır.
- `README.md` ve `CLAUDE.md`'ye kısa not (tanım ve neden tahmin yerine puan kullanıldığı).

## Hedef dışı / kaçınılacaklar

- Puana yaptırım yok; sıralama değişmez.
- Devam eden haftada yanlış işaret olmamalı.
- Geri dönen takım "aktif değil" gibi görünmemeli (soluk rozet).
