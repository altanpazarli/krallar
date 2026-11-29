# Paylaşım görseli ve sayfa ikonu — kısa tasarım

## Amaç

Sayfa linki WhatsApp grubunda paylaşılınca görselli bir önizleme kartı çıksın; sayfanın sekme ve
ana ekran ikonu olsun. Kullanıcı tercihi: minimal.

## Kararlar

- **Sabit kart** (seçenek A, kullanıcı seçti): haftalık değişen görsel yok, önbellek derdi yok.
- **Görünüm A · Gece** (kullanıcı seçti): `#12161C` zemin, üstte küçük "TFF Fantezi Lig"
  (Barlow Condensed 600, `#B9C0CA`), "Krallar Ligi" (Barlow Condensed 700, beyaz), sağda `#0B6E4F`
  yuvarlatılmış kutuda beyaz taç. Başka metin yok ("MH3'ten itibaren…" ve "Her gün güncellenir"
  kullanıcı isteğiyle çıkarıldı). Takım adı yok (görsel herkese açık).
  Tuval: https://claude.ai/artifact/Rx5zk8ncY6DcjNkfnHrjHT (özel).
- **İkon** — *benim kararım:* 1 numara, yeşil `#0B6E4F` kutuda beyaz taç (kartın sağındaki öğenin aynısı).
- *Benim kararım:* "TFF Fantezi Lig" üst yazısı kalır (kullanıcı yalnız iki metni çıkardı).

## Yaklaşımlar

1. **Bir kez üretilen PNG'ler repoda (seçilen).** Kart ve ikonun HTML kaynağı repoda; PNG'ler headless
   Chrome ekran görüntüsüyle bir kez üretilip commit edilir; her çalıştırma `site/`'a kopyalar.
2. Python'da (Pillow) her çalıştırmada çizmek: sabit görsel için gereksiz bağımlılık ve kod. Elendi.
3. SVG ile yetinmek: WhatsApp önizlemede SVG göstermiyor. Elendi (sekme ikonu için SVG ayrıca eklenebilir).

## Yapılacaklar

- `krallar/static/`: `og.png` (1200×630, <300 KB), `apple-touch-icon.png` (180×180), `favicon-32.png`,
  `favicon.svg`; kaynaklar `krallar/static/src/og.html`, `icon.html` (yeniden üretmek için).
- `__main__.main`: her çalıştırmada `krallar/static/` içindeki görselleri `site/`'a kopyala.
- `render.py` `<head>`: `og:type`, `og:title` "Krallar Ligi", `og:description` "TFF Fantezi Lig",
  `og:url` ve `og:image` mutlak (`https://altanpazarli.github.io/krallar/…`), `og:image:width/height`,
  `twitter:card` `summary_large_image`, `<link rel="icon">` (svg + png), `<link rel="apple-touch-icon">`.
- Testler: head etiketleri (mutlak og:image), kopyalama.
- README/CLAUDE.md'ye kısa not (görseli yeniden üretme komutu; WhatsApp önbelleği).

## Bilinen sınır

WhatsApp bir linkin önizlemesini önbelleğe alır; daha önce paylaşılmış link bir süre görselsiz
görünebilir.
