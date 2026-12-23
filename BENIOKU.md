# Filom 1.2.0

Şirket araçlarının alımı, kiralanması, HGS, yakıt, bakım, sigorta, muayene, ceza, MTV, hasar ve zimmet takibi.

## Kurulum
1. `Arkadasa gonder\Filom.exe` dosyasını çift tıklayın. Kendini kurar, masaüstüne ve Başlat menüsüne kısayol koyar.
2. Windows "bilgisayarınızı korudu" derse: dosya imzasız olduğu için çıkar. Dosyanın size güvendiğiniz kişiden geldiğinden eminseniz "Ek bilgi" → "Yine de çalıştır".
3. Yeni sürüm gelince yeni exe'yi çift tıklamanız yeterli, kayıtlar korunur.

Gerekenler: Windows 10 ya da 11, Edge ya da Chrome.

## Kullanım
Uygulamadaki **Kılavuz** ekranında her iş adım adım anlatılır. Denemek için **Ayarlar → Örnek veriyi aç**.
**Bugün** ya da **Raporlar** ekranındaki **Tümünü Excel'e aktar** düğmesi bütün kayıtları tek Excel dosyasına döker.
Pencere kapanınca Filom saatin yanında çalışmaya devam eder. Tam kapatmak için simgeye sağ tıklayıp **Çıkış**.

## Veriler nerede
`%LOCALAPPDATA%\Filom`: kayıtlar `filom.db`, evraklar `ekler`, yedekler `yedekler`. İnternete hiçbir şey gönderilmez.
Bilgisayar değişirse: Ayarlar → Tam yedek al, yeni bilgisayarda Ayarlar → Dosyadan geri yükle.

## Geliştirme
`filom.pyw` pencere ve sunucu, `cekirdek.py` veri ve hesaplar, `ornek.py` örnek veri, `arayuz.html` ekranlar. Derleme: `build.bat`.
