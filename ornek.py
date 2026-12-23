# -*- coding: utf-8 -*-
"""Örnek veri modu: tamamı uydurma araç, kişi ve firmalarla dolu ayrı bir veritabanı."""
import random
from datetime import date, timedelta

from cekirdek import ay_ekle


def doldur(d):
    R = random.Random(7)
    b = date.today()
    g = lambda n: (b + timedelta(days=n)).isoformat()
    with d.islem():
        K = lambda t, **k: d.kaydet(t, k, onay=True)[0]
        f = {}
        for u, t, y in (("Örnek Filo Kiralama A.Ş.", "Kiralama firması", "Selin Örnek"), ("Deneme Rent Oto Ltd.", "Kiralama firması", "Kaan Deneme"), ("Numune Filo Çözümleri", "Kiralama firması", "Ece Numune"),
                        ("Örnek Otomotiv Bayi", "Bayi / galeri", "Mert Örnek"), ("Usta Örnek Oto Servis", "Servis", "Hasan Usta"), ("Deneme Yetkili Servis", "Servis", "Derya Deneme"),
                        ("Örnek Sigorta Acentesi", "Sigorta acentesi", "Pınar Örnek"), ("Numune Petrol", "Akaryakıt", ""), ("Örnek Lastik Oteli", "Lastikçi", "Okan Örnek")):
            f[u] = K("tedarikci", unvan=u, tur=t, yetkili=y, telefon="0212 000 00 00", puan=R.randint(3, 5))
        F = list(f.values())
        s = [K("surucu", ad=a, sicil=f"P{100 + i}", departman=dp, gorev=gr, durum="Aktif", ehliyet_sinif=eh, telefon="0500 000 00 00", ehliyet_bitis=g(R.randint(200, 2500)) if i != 3 else g(18),
               src_bitis=(g(-4) if i == 7 else g(400)) if eh == "C" else None, psiko_bitis=g(300) if eh == "C" else None)
             for i, (a, dp, gr, eh) in enumerate((("Ahmet Örnek", "Satış", "Bölge müdürü", "B"), ("Ayşe Deneme", "Satış", "Satış uzmanı", "B"), ("Burak Numune", "Şantiye", "Saha mühendisi", "B"), ("Cem Örnek", "Şantiye", "Formen", "B"),
                                                  ("Deniz Deneme", "Yönetim", "Genel müdür", "B"), ("Elif Numune", "Satınalma", "Uzman", "B"), ("Fatih Örnek", "Lojistik", "Şoför", "C"), ("Gökhan Deneme", "Lojistik", "Şoför", "C"),
                                                  ("Hande Numune", "Satış", "Satış uzmanı", "B"), ("İsmail Örnek", "Teknik servis", "Teknisyen", "B"), ("Kemal Deneme", "Teknik servis", "Teknisyen", "B")))]
        M, U, KK = "Şirket malı", "Uzun dönem kiralık", "Kısa dönem kiralık"
        L = [("34 ORN 001", "Volkswagen", "Passat", 2024, "Otomobil", "Benzin", U, "Yönetim", 4, 62000, 0), ("34 ORN 002", "Renault", "Megane", 2023, "Otomobil", "Dizel", U, "Satış", 0, 48500, 0),
             ("34 ORN 003", "Fiat", "Egea", 2024, "Otomobil", "Dizel", U, "Satış", 1, 33500, 1), ("34 ORN 004", "Fiat", "Egea", 2024, "Otomobil", "Dizel", U, "Satış", 8, 33500, 1),
             ("34 ORN 005", "Toyota", "Corolla", 2023, "Otomobil", "Hibrit", U, "Satınalma", 5, 41000, 2), ("34 ORN 006", "Ford", "Ranger", 2022, "Kamyonet / Pikap", "Dizel", M, "Şantiye", 2, 1450000, 3),
             ("34 ORN 007", "Mitsubishi", "L200", 2021, "Kamyonet / Pikap", "Dizel", M, "Şantiye", 3, 1180000, 3), ("34 ORN 008", "Ford", "Transit", 2020, "Panelvan", "Dizel", M, "Lojistik", 6, 920000, 3),
             ("34 ORN 009", "Isuzu", "NPR", 2019, "Kamyon", "Dizel", M, "Lojistik", 7, 1650000, 3), ("34 ORN 010", "Fiat", "Doblo", 2021, "Hafif ticari", "Dizel", M, "Teknik servis", 9, 640000, 3),
             ("34 ORN 011", "Ford", "Courier", 2022, "Hafif ticari", "Dizel", M, "Teknik servis", 10, 710000, 3), ("34 ORN 012", "Dacia", "Duster", 2023, "SUV", "Benzin", KK, "Şantiye", None, 45000, 1)]
        tuk = {"Otomobil": 5.6, "SUV": 7.4, "Kamyonet / Pikap": 9.2, "Panelvan": 9.8, "Kamyon": 17.5, "Hafif ticari": 6.3}
        for n, (p, mr, md, yil, tip, yk, sh, dp, su, bed, fi) in enumerate(L):
            aylik = R.randint(1500, 3200)
            km0 = (b.year - yil) * 21000 + R.randint(2000, 9000)
            a = K("arac", plaka=p, marka=mr, model=md, yil=yil, tip=tip, yakit=yk, vites="Otomatik" if n < 5 else "Manuel", sahiplik=sh, durum="Aktif" if su is not None else "Boşta", departman=dp, lokasyon="Şantiye A" if dp == "Şantiye" else "Merkez",
                  alim_tarihi=f"{yil}-04-15" if sh == M else None, alim_bedeli=bed if sh == M else None, tedarikci_id=F[fi], hgs_no=f"HGS-{1000 + n}", bakim_aralik_km=15000, bakim_aralik_ay=12, renk=R.choice(["Beyaz", "Gri", "Siyah"]))
            if su is not None:
                K("zimmet", arac_id=a, surucu_id=s[su], baslangic=g(-390), teslim_km=km0, yakit_seviye="Dolu", aksesuar="Ruhsat, poliçe, yedek anahtar, stepne")
            if sh != M:
                bas = ay_ekle(b, -(13 + n) if sh == U else -2)
                bit = ay_ekle(bas, 36 if sh == U else 3)
                if n == 1:
                    bas, bit = ay_ekle(b, -35) + timedelta(days=6), ay_ekle(b, 1) + timedelta(days=6)
                K("kira", arac_id=a, tedarikci_id=F[fi], tur="Uzun dönem kiralama" if sh == U else "Kısa dönem kiralama", durum="Devam ediyor", baslangic=bas.isoformat(), bitis=bit.isoformat(), bildirim_gun=60, bedel_tipi="Aylık", aylik_bedel=bed, para_birimi="TL",
                  kdv=20, artis=25 if sh == U else 0, odeme_gunu=(b + timedelta(days=4)).day if n in (0, 2, 3) else 15, gecmis_odendi=1, baslangic_km=max(0, km0 - aylik * max(0, (date.today() - bas).days // 30 - 13)) if sh == U else km0 + aylik * 11, km_limit=20000 if n == 2 else 30000,
                  asim_ucreti=4.5, bakim_dahil=1, lastik_dahil=1, sigorta_dahil=1, ikame_dahil=1, sozlesme_no=f"SZ-{n + 1:03d}")
            else:
                for y in (0, 1):
                    kay = {5: 12, 8: -3, 9: 25}.get(n, 60 + 23 * n)
                    K("police", arac_id=a, tur="Zorunlu trafik", sirket="Örnek Sigorta", tedarikci_id=F[6], police_no=f"T{n}{y}0001", baslangic=g(kay - 365 * (y + 1)), bitis=g(kay - 365 * y), tutar=R.randint(9000, 19000))
                    K("police", arac_id=a, tur="Kasko", sirket="Örnek Sigorta", tedarikci_id=F[6], police_no=f"K{n}{y}0001", baslangic=g(kay + 20 - 365 * (y + 1)), bitis=g(kay + 20 - 365 * y), tutar=R.randint(22000, 48000))
                K("muayene", arac_id=a, tur="Araç muayenesi", tarih=g({6: -351, 7: -369}.get(n, -40 - 20 * n)), sonuc="Geçti", gecerlilik=g({6: 14, 7: -4}.get(n, 325 - 20 * n)), istasyon="Örnek İstasyon", tutar=2620)
                for y in {b.year - 1, b.year}:
                    for tk, ay in (("1. taksit (Ocak)", 1), ("2. taksit (Temmuz)", 7)):
                        if date(y, ay, 28) < b:
                            K("vergi", arac_id=a, yil=y, taksit=tk, tutar=R.randint(1800, 5200), odeme_tarihi=date(y, ay, 28).isoformat())
                K("lastik", arac_id=a, mevsim="Yaz", durum="Takılı" if n == 9 else "Depoda", marka="Örnek Lastik", ebat="205/65 R16", adet=4, takilma_tarihi=g(-240), takilma_km=km0 + aylik * 5, depo="Örnek Lastik Oteli", tutar=0)
                if n != 9:
                    K("lastik", arac_id=a, mevsim="Kış", durum="Takılı", marka="Örnek Lastik", ebat="205/65 R16", adet=4, takilma_tarihi=g(-45), takilma_km=km0 + aylik * 11, tedarikci_id=F[8], tutar=R.randint(14000, 26000))
            # yakıt
            gun, km = -385, km0 + 50
            while gun < -1:
                ar = R.randint(9, 17)
                yol = aylik * ar / 30 * R.uniform(.85, 1.15)
                gun, km = gun + ar, km + yol
                if gun >= 0:
                    break
                lt = yol * tuk[tip] / 100 * R.uniform(.93, 1.07) * (1.6 if n == 7 and gun > -20 else 1)
                fy = 46 + (gun + 385) * .032
                K("yakit", arac_id=a, tarih=g(gun), km=int(km), litre=round(lt, 2), birim_fiyat=round(fy, 2), tutar=round(lt * fy, 2), dolu=1, istasyon="Numune Petrol", sehir=R.choice(["İstanbul", "Kocaeli", "Bursa"]), fis_no=f"F{R.randint(10000, 99999)}")
            K("hgs", arac_id=a, tur="Bakiye tespiti", tarih=g(-180), tutar=500)
            top = 500
            for gg in sorted(R.sample(range(-179, 0), R.randint(35, 70))):
                t = R.choice([47, 59, 118, 74.5, 95])
                if top < 300 and not (n in (3, 9) and gg > -30):
                    K("hgs", arac_id=a, tur="Yükleme", tarih=g(gg), tutar=1000, yer="Banka")
                    top += 1000
                K("hgs", arac_id=a, tur="Geçiş", tarih=g(gg), saat=f"{R.randint(6, 21):02d}:{R.randint(0, 59):02d}", tutar=t, yer=R.choice(["Kuzey Marmara - Odayeri", "Çamlıca", "Osmangazi Köprüsü", "Mahmutbey", "FSM Köprüsü"]))
                top -= t
            son = int(km)
            for y, t in ((-300, "Periyodik bakım"), (-40 - 9 * n, R.choice(["Arıza / onarım", "Fren", "Akü"])) if sh == M else (-120, "Periyodik bakım")):
                bk = km0 + int(aylik * (385 + y) / 30)
                K("bakim", arac_id=a, tarih=g(y), cikis=g(y + R.randint(0, 3)), tur=t, tedarikci_id=F[4 + n % 2], km=bk, islem="Yağ, filtre ve genel kontrol" if t == "Periyodik bakım" else "Parça değişimi", parca=0 if sh != M else R.randint(2500, 9500), iscilik=0 if sh != M else R.randint(1200, 4000),
                  sonraki_km=(son + 600 if n == 5 else son - 350 if n == 10 else bk + 40000) if t == "Periyodik bakım" else None)
        K("ceza", arac_id=2, tarih=g(-20), teblig_tarihi=g(-9), tur="Hız ihlali", tutanak_no="MA-000001", yer="O-4", tutar=2167, rucu="Sürücüden tahsil edilecek")
        K("ceza", arac_id=6, tarih=g(-75), teblig_tarihi=g(-60), tur="Hatalı park", tutanak_no="MA-000002", tutar=993, odeme_tarihi=g(-50), odenen=744.75, rucu="Şirket")
        K("ceza", arac_id=3, tarih=g(-140), teblig_tarihi=g(-125), tur="Cep telefonu", tutanak_no="MA-000003", tutar=2167, odeme_tarihi=g(-118), odenen=1625.25, rucu="Sürücüden tahsil edilecek")
        K("hgs", arac_id=8, tur="İhlalli geçiş", tarih=g(-10), saat="08:14", tutar=118, yer="Osmangazi Köprüsü")
        K("hasar", arac_id=7, tarih=g(-33), tur="Park halinde hasar", durum="Onarımda", sirket="Örnek Sigorta", dosya_no="HD-2201", hasar_tutari=38500, sigorta_odeme=33500, sirket_payi=5000, aciklama="Sağ arka çamurluk ve tampon")
        K("hasar", arac_id=10, tarih=g(-190), tur="Cam", durum="Kapandı", sirket="Örnek Sigorta", hasar_tutari=7800, sigorta_odeme=7800, sirket_payi=0)
        for n in range(26):
            K("gider", arac_id=R.randint(1, 12), tarih=g(-R.randint(1, 360)), tur=R.choice(["Otopark", "Yıkama", "Çekici", "Araç takip"]), tutar=R.randint(150, 2400))
        t1 = K("talep", baslik="Satış ekibi için 3 binek araç", tarih=g(-12), tur="Uzun dönem kiralama", durum="Yeni", oncelik="Yüksek", talep_eden="Ahmet Örnek", departman="Satış", adet=3, ihtiyac_tarihi=g(20), butce=4200000, ozellik="C segment, otomatik, yıllık 30.000 km", gerekce="Bölge genişlemesi")
        for fi, ar, fy, km, tg, art, la in ((0, "Renault Megane Touch", 37500, 30000, 15, 25, 1), (1, "Fiat Egea Lounge", 33900, 25000, 7, 30, 0), (2, "Toyota Corolla Dream", 39800, 30000, 30, 20, 1)):
            K("teklif", talep_id=t1, tedarikci_id=F[fi], tarih=g(-6), gecerlilik=g(4 + fi * 6), tur="Kiralama", arac_tanim=ar, yil=b.year, adet=3, birim_fiyat=fy, para_birimi="TL", kdv=20, sure_ay=36, artis=art, km_limit=km, asim_ucreti=4 + fi, teslim_gun=tg, odeme_vadesi=30, bakim_dahil=1, lastik_dahil=la, sigorta_dahil=1, ikame_dahil=int(fi != 1))
        K("talep", baslik="Şantiye B için pikap", tarih=g(-3), tur="Karar verilecek", durum="Yeni", talep_eden="Burak Numune", departman="Şantiye", adet=1, ihtiyac_tarihi=g(45), butce=1900000)
        K("gorev", baslik="Kiralama firmasıyla yenileme görüşmesi", tarih=g(1), arac_id=2, oncelik="Yüksek")
        K("gorev", baslik="Yıl sonu km okumalarını topla", tarih=g(3))
