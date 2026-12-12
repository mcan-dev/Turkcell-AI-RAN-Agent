# AI-RAN Enerji Yönetim Ajanı

![tests](https://github.com/mcan-dev/Turkcell-AI-RAN-Agent/actions/workflows/tests.yml/badge.svg)

5G baz istasyonlarında enerji tüketimini azaltmak için geliştirilen karar ajanı. LSTM modelinin trafik tahminini ve şebeke olaylarını (maç, konser, acil durum) değerlendirir, istasyonun çalışma modunu (**ECO / STANDARD / PERFORMANCE**) ve buna bağlı güç seviyesi ile aktif anten sayısını belirler.

Turkcell AI-RAN Karar Destek ve Enerji Yönetim Ajanı projesi kapsamında geliştirildi (01/2026 – 02/2026).

## Ekip ve rolüm

| Bileşen | Geliştiren |
|---|---|
| LSTM trafik tahmin modeli | Ekip arkadaşım (bu repoda yer almıyor; çıktısı `data/` altında örneklenmiştir) |
| Karar motoru, Gemini ajanı, kontrol paneli, testler | Mustafacan Ünal |

## Mimari

```
 LSTM çıktısı (JSON) ──► lstm_input ──► LstmForecast (%yük, derin uyku önerisi)
                                              │
              şebeke olayı, saat ─────────────┤
                                              ▼
                                  ┌──────── llm_agent ────────┐
                                  │ Gemini'ye prompt gönder   │
                                  │ JSON yanıtını doğrula     │
                                  └───────┬──────────┬────────┘
                                   geçerli│          │hata / geçersiz yanıt
                                          ▼          ▼
                                       Karar    decision_engine (kural tabanlı yedek)
                                          │          │
                                          └────┬─────┘
                                               ▼
                       mod · güç seviyesi · anten sayısı · güven skoru · kaynak
                                               ▼
                                     Streamlit kontrol paneli
```

| Modül | Görev |
|---|---|
| `src/airan_agent/lstm_input.py` | LSTM çıktısını okur, doğrular ve 0–100 aralığında yüzdeye çevirir |
| `src/airan_agent/decision_engine.py` | Kural tabanlı karar motoru (saf fonksiyonlar, API'ye bağımlı değil) |
| `src/airan_agent/llm_agent.py` | Gemini ile karar; yanıt doğrulama; hata durumunda kural motoruna düşme |
| `app/dashboard.py` | Girdileri seçip kararı ve JSON aksiyonunu gösteren Streamlit paneli |
| `scripts/list_models.py` | API anahtarının erişebildiği Gemini modellerini listeler |

## Karar kuralları

Öncelik sırasıyla:

1. Şebeke olayı varsa (maç, konser, acil durum) → **PERFORMANCE** (yüksek güç, 4 anten). Olaylar LSTM'in geçmiş veriden göremeyeceği ani trafik artışlarıdır, bu yüzden tahmini geçersiz kılar.
2. Tahmini yük %15'in altındaysa ya da LSTM derin uyku öneriyorsa → **ECO** (düşük güç, 1 anten)
3. Diğer durumlar → **STANDARD** (orta güç, 2 anten)

**Güven skoru** kural tabanlıdır, istatistiksel bir olasılık değildir: model ile kurallar aynı yönü gösterdiğinde yükselir (0,99), olay var ama tahmin düşükse düşer (0,70).

## Gereksinim – test eşleşmesi

| No | Gereksinim | Test |
|---|---|---|
| KM-1 | Şebeke olayı, yükten bağımsız olarak PERFORMANCE moduna geçirir | `test_event_forces_performance_mode` |
| KM-2 | Düşük yük ya da derin uyku önerisi ECO moduna geçirir | `test_low_load_or_deep_sleep_selects_eco` |
| KM-3 | %15 ve üstü yük, derin uyku yoksa STANDARD moddur | `test_normal_load_selects_standard` |
| KM-4 | Her mod doğru güç seviyesi ve anten sayısıyla eşleşir | `test_mode_settings` |
| KM-5 | Güven skoru her zaman 0–1 aralığındadır | `test_confidence_in_range`, `test_confidence_rules` |
| KM-6 | Geçersiz yük ve bilinmeyen olaylar reddedilir | `test_invalid_input_rejected` |
| LG-1 | LSTM tahmini yüzdeye çevrilir | `test_prediction_converted_to_percent` |
| LG-2 | Aralık dışı tahminler 0–100'e sabitlenir | `test_prediction_clamped` |
| LG-3 | Eksik alanlı LSTM çıktısı reddedilir | `test_missing_field_rejected` |
| LA-1 | Prompt tüm girdileri içerir | `test_prompt_contains_inputs` |
| LA-2 | Geçerli model yanıtı karara çevrilir | `test_valid_response_parsed` |
| LA-3 | Bilinmeyen mod, aralık dışı skor ve bozuk JSON reddedilir | `test_invalid_response_rejected` |
| LA-4 | API hatasında kural motoruyla karar üretilmeye devam edilir | `test_fallback_on_api_error` |
| LA-5 | Biçimsiz model yanıtında kural motoruna düşülür | `test_fallback_on_bad_response` |

Testler gerçek API'yi çağırmaz, sahte model kullanır. Bu sayede anahtar olmadan ve her push'ta GitHub Actions üzerinde çalışırlar.

## Kurulum ve çalıştırma

Python 3.11+ gerekir.

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -v                          # testler (API anahtarı gerekmez)
streamlit run app/dashboard.py     # kontrol paneli
```

Gemini ile karar vermek için `.env.example` dosyasını `.env` adıyla kopyalayıp kendi anahtarını yaz. `.env` dosyası `.gitignore` ile repodan dışlanır.

```bash
PYTHONPATH=src python -m airan_agent.llm_agent    # iki örnek senaryo
```

## Tasarım kararları

- **Yedek karar motoru:** LLM yanıtı ağ, kota ya da biçim nedeniyle her an başarısız olabilir. Baz istasyonu kararı ise beklemeye alınamaz; bu yüzden her hata durumunda deterministik kural motoru devreye girer ve kararın hangi kaynaktan geldiği çıktıda belirtilir.
- **LLM çıktısının doğrulanması:** Modelin döndürdüğü mod, izin verilen üç moddan biri değilse ya da güven skoru 0–1 dışındaysa yanıt kullanılmaz.
- **Tasarruf tahmini kaldırıldı:** İlk sürümde LLM'den "tahmini tasarruf (kWh)" isteniyordu. Sistemde bir enerji tüketim modeli olmadığı için bu sayı ölçüme değil modelin uydurmasına dayanacaktı, bu yüzden çıktıdan çıkarıldı.

## Sınırlamalar

- LSTM modeli bu repoda yer almıyor; panel, örnek bir LSTM çıktısıyla (`data/sample_lstm_output.json`) çalışır.
- Eşik değerleri (%15, anten sayıları) pilot çalışma için seçilmiş temsili değerlerdir, gerçek şebeke ölçümleriyle kalibre edilmemiştir.
