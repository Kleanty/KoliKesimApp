# Değişiklik Günlüğü

## v1.1.0 — 2026-12-21

### Düzeltildi
- 0201/0202/0203: tüm kapaklar artık aynı uzunlukta (W/2; 0203'te ≈W). Yan kapaklar eskiden L/2 idi.
- 0301: gerçek iki tepsili teleskop açınımı.
- Yanlış etiketli `0217` kaldırıldı (eski projeler `0301`e eşlenir).

### Düzeltildi (ek)
- `pillow`: çok kısa/dar ölçülerde geometri hatası.

### Eklendi
- Yeni tipler: `0204`, `ste` (Straight Tuck End), `rte` (Reverse Tuck End), `pillow`, `hex` (altıgen tepsi).
- PDF dışa aktarma (1:1 ölçekli vektör).
- Lazer: DXF'te birleştirilmiş kontürler (LWPOLYLINE), CUT en sonda; kerf telafisi;
  katlama (score) parametreleri; CO2/diyot kalınlık uyarıları.
- MIT lisansı.
- Testler: 88 -> 101.
