# -*- coding: utf-8 -*-
"""python -m unittest testler/test_cekirdek.py  (geçici klasörde çalışır, gerçek veriye dokunmaz)"""
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cekirdek import Depo, Hata, plaka_duzelt, sayi_oku, tablo_oku, tarih_oku, xlsx_oku, xlsx_yaz  # noqa: E402

B = date.today()
g = lambda n: (B + timedelta(days=n)).isoformat()


class Test(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Depo(self.t.name)

    def tearDown(self):
        self.d.kapat()
        self.t.cleanup()

    def k(self, tablo, onay=False, **x):
        return self.d.kaydet(tablo, x, onay)[0]

    def arac(self, p="34abc123", **x):
        return self.k("arac", **{**dict(plaka=p, marka="Fiat", sahiplik="Şirket malı", durum="Aktif", tip="Otomobil"), **x})

    def uy(self, tip=None):
        return [u for u in self.d.durum()[2] if tip in (None, u["tip"])]

    def test_okuma(self):
        for a, b in (("1.234,56 TL", 1234.56), ("1,234.56", 1234.56), ("33.500", 33500), ("33.5", 33.5), ("47,5", 47.5), ("", None), ("₺1.000", 1000)):
            self.assertEqual(sayi_oku(a), b, a)
        self.assertEqual(tarih_oku("05.03.2026 14:07"), ("2026-03-05", "14:07"))
        self.assertEqual(tarih_oku(46000)[0], "2025-12-09")
        self.assertEqual(plaka_duzelt("34 abc-123"), "34 ABC 123")
        self.assertEqual(plaka_duzelt("06ıi12"), "06 II 12")

    def test_plaka_tek(self):
        self.arac()
        with self.assertRaises(Hata):
            self.arac("34 ABC 123")

    def test_kira_plani(self):
        a, f = self.arac(sahiplik="Uzun dönem kiralık"), self.k("tedarikci", unvan="X")
        kid = self.k("kira", arac_id=a, tedarikci_id=f, tur="Uzun dönem kiralama", durum="Devam ediyor", baslangic="2030-01-31", bitis="2032-01-31", bedel_tipi="Aylık", aylik_bedel="10.000", kdv=20, artis=50, odeme_gunu=31, gecmis_odendi=1)
        p = sorted(self.d.satirlar("kira_odeme"), key=lambda r: r["vade"])
        self.assertEqual((len(p), p[0]["tutar"], p[12]["tutar"], p[1]["vade"]), (24, 10000, 15000, "2030-02-28"))
        self.k("kira_odeme", id=p[0]["id"], fatura_no="F1", tutar=9999)
        self.k("kira", id=kid, aylik_bedel=20000)
        p = sorted(self.d.satirlar("kira_odeme"), key=lambda r: r["vade"])
        self.assertEqual((len(p), p[0]["tutar"], p[1]["tutar"]), (24, 9999, 20000))
        self.d.sil("kira", [kid])
        self.assertEqual(self.d.satirlar("kira_odeme"), [])
        self.d.geri_al("kira", kid)
        self.assertEqual(len(self.d.satirlar("kira_odeme")), 24)

    def test_zimmet_ve_ceza(self):
        a, s1, s2 = self.arac(), self.k("surucu", ad="A", durum="Aktif"), self.k("surucu", ad="B", durum="Aktif")
        self.k("zimmet", arac_id=a, surucu_id=s1, baslangic=g(-30), teslim_km=100)
        with self.assertRaises(Hata) as e:
            self.k("zimmet", arac_id=a, surucu_id=s2, baslangic=g(-10), teslim_km=900)
        self.assertEqual(e.exception.kod, "onay")
        self.k("zimmet", True, arac_id=a, surucu_id=s2, baslangic=g(-10), teslim_km=900)
        z = self.d.satirlar("zimmet")
        self.assertEqual((z[0]["bitis"], z[0]["iade_km"]), (g(-10), 900))
        c = self.k("ceza", arac_id=a, tarih=g(-20), tutar=1000, teblig_tarihi=g(-18))
        self.assertEqual(self.d.bul("ceza", c)["surucu_id"], s1)
        self.assertEqual(self.d.durum()[1][a]["surucu_id"], s2)
        with self.assertRaises(Hata):
            self.k("zimmet", True, arac_id=a, surucu_id=s1, baslangic=g(-25), bitis=g(-5))

    def test_hatirlatma(self):
        a = self.arac(muayene_bitis=g(-2))
        self.assertEqual(self.uy("Muayene")[0]["onem"], "kritik")
        self.k("muayene", arac_id=a, tur="Araç muayenesi", tarih=g(0), gecerlilik=g(700), sonuc="Geçti")
        self.assertEqual(self.uy("Muayene"), [])
        self.k("hgs", arac_id=a, tur="Yükleme", tarih=g(-3), tutar=300)
        self.k("hgs", arac_id=a, tur="Geçiş", tarih=g(-2), tutar=100)
        self.assertEqual(self.d.durum()[1][a]["hgs"], 200)
        self.assertEqual(len(self.uy("HGS")), 1)
        self.k("hgs", arac_id=a, tur="Bakiye tespiti", tarih=g(-1), tutar=900)
        self.assertEqual(self.uy("HGS"), [])
        self.k("arac", id=a, durum="Satıldı")
        self.assertEqual(self.uy("Muayene"), [])

    def test_toplu(self):
        self.arac()
        S = [{"arac_id": "34ABC123", "tarih": "01.02.2026 08:15", "tutar": "47,50", "yer": "Çamlıca"}] * 2 + [{"arac_id": "06 X 1234", "tarih": 46000, "tutar": 10}, {"arac_id": "34 ABC 123", "tarih": "abc", "tutar": 1}]
        r, _ = self.d.toplu("hgs", S, False, True)
        self.assertEqual(r["sayi"], {"yeni": 2, "guncel": 0, "tekrar": 1, "hata": 1})
        self.assertEqual((self.d.satirlar("hgs"), len(self.d.satirlar("arac"))), ([], 1))
        self.d.toplu("hgs", S, True, True)
        self.assertEqual((len(self.d.satirlar("hgs")), self.d.satirlar("hgs")[0]["saat"], len(self.d.satirlar("arac"))), (2, "08:15", 2))
        self.assertEqual(self.d.toplu("hgs", S, True, True)[0]["sayi"]["tekrar"], 3)
        self.d.toplu("arac", [{"plaka": "34abc123", "renk": "Mavi"}], True)
        x = self.d.satirlar("arac")[0]
        self.assertEqual((x["renk"], x["marka"], x["durum"]), ("Mavi", "Fiat", "Aktif"))

    def test_satinalma(self):
        f = self.k("tedarikci", unvan="Y")
        t = self.k("talep", baslik="T", tarih=g(0), tur="Uzun dönem kiralama", durum="Yeni", adet=2)
        tk = [self.k("teklif", talep_id=t, tedarikci_id=f, tarih=g(0), tur="Kiralama", arac_tanim="Fiat Egea", birim_fiyat=p, sure_ay=12, para_birimi="TL") for p in (30000, 28000)]
        self.d.teklif_sec(tk[1])
        self.assertEqual(self.d.bul("talep", t)["durum"], "Onayda")
        ids, _ = self.d.teslim_al({"teklif_id": tk[1], "plakalar": ["34 AA 11", "34 AA 12"], "tarih": g(0)})
        self.assertEqual((len(ids), len(self.d.satirlar("kira_odeme")), self.d.bul("talep", t)["durum"]), (2, 24, "Teslim alındı"))
        with self.assertRaises(Hata):  # ikinci plaka çakışınca hiçbiri açılmaz
            self.d.teslim_al({"teklif_id": tk[1], "plakalar": ["34 AA 13", "34 AA 11"]})
        self.assertEqual(len(self.d.satirlar("arac")), 2)

    def test_excel(self):
        b = xlsx_yaz([{"ad": "A/B", "sutunlar": [{"ad": "Plaka"}, {"ad": "Tarih", "tip": "tarih"}, {"ad": "Tutar", "tip": "para"}], "satirlar": [["34 <A> & 1", "2026-03-05", 12.5], [None, None, 3]], "toplam": ["Toplam", None, 15.5]}])
        s = xlsx_oku(b)[0]["satirlar"]
        self.assertEqual(s[1], ["34 <A> & 1", "2026-03-05", 12.5])
        self.assertEqual(tablo_oku("Plaka;Tutar\n34 A 1;1,5\n".encode("cp1254"))[0]["satirlar"][1], ["34 A 1", "1,5"])
        self.assertEqual(tablo_oku(b"<table><tr><td>a</td><td>b</td></tr></table>")[0]["satirlar"], [["a", "b"]])

    def test_yedek(self):
        a = self.arac()
        self.d.ek_ekle("arac", a, "ruhsat.pdf", b"x")
        with self.assertRaises(Hata):
            self.d.ek_ekle("arac", a, "kotu.exe", b"x")
        y = self.d.yedek_al(tam_yedek=True)
        self.arac("06 B 1")
        os.remove(self.d.ek_yolu(1))
        self.d.yedekten_don(os.path.join(self.d.yedekler, y))
        self.assertEqual(len(self.d.satirlar("arac")), 1)
        self.assertTrue(self.d.ek_yolu(1))

    def test_bozuk_dosya(self):
        self.arac()
        self.d.yedek_al()
        self.d.kapat()
        for s in ("-wal", "-shm"):
            if os.path.exists(self.d.yol + s):
                os.remove(self.d.yol + s)
        with open(self.d.yol, "wb") as f:
            f.write(b"bozuk" * 1000)
        self.d = Depo(self.t.name)
        self.assertEqual(len(self.d.satirlar("arac")), 1)
        self.assertIn("yedeğinden", self.d.kurtarma)

    def test_km_tarihi_ve_bakiye_sirasi(self):
        a = self.arac(km=120000, alim_tarihi="2021-01-01")
        self.assertEqual(self.d.bul("arac", a)["km_tarih"], g(0))
        self.k("arac", id=a, km_tarih=g(-9))
        self.k("arac", id=a, km=121000, km_tarih=g(-9))
        self.assertEqual(self.d.bul("arac", a)["km_tarih"], g(0))
        self.k("hgs", arac_id=a, tur="Geçiş", tarih=g(-1), saat="09:00", tutar=50)
        self.k("hgs", arac_id=a, tur="Bakiye tespiti", tarih=g(-1), tutar=500)
        self.assertEqual(self.d.durum()[1][a]["hgs"], 500)

    def test_ondalik_ve_kur(self):
        a, f = self.arac(), self.k("tedarikci", unvan="X")
        y = self.k("yakit", arac_id=a, tarih=g(0), litre="42.125", birim_fiyat="58.499", tutar="2.464,27")
        self.assertEqual((self.d.bul("yakit", y)["litre"], self.d.bul("yakit", y)["birim_fiyat"], self.d.bul("yakit", y)["tutar"]), (42.125, 58.499, 2464.27))
        k = dict(arac_id=a, tedarikci_id=f, tur="Leasing", durum="Devam ediyor", baslangic=g(0), bitis=g(90), bedel_tipi="Aylık", aylik_bedel=1000, para_birimi="EUR")
        with self.assertRaises(Hata):
            self.k("kira", **k)
        self.k("kira", **k, kur="48.125")
        self.assertEqual(self.d.satirlar("kira_odeme")[0]["tutar"], 48125)

    def test_filodan_cikar(self):
        a, f, s = self.arac(sahiplik="Uzun dönem kiralık"), self.k("tedarikci", unvan="X"), self.k("surucu", ad="S", durum="Aktif")
        self.k("zimmet", arac_id=a, surucu_id=s, baslangic=g(-50), teslim_km=10)
        self.k("kira", arac_id=a, tedarikci_id=f, tur="Uzun dönem kiralama", durum="Devam ediyor", baslangic=g(-50), bitis=g(700), bedel_tipi="Aylık", aylik_bedel=1000)
        self.d.filodan_cikar({"id": a, "tur": "iade", "tarih": g(0), "km": "9.000"})
        self.assertEqual((self.d.satirlar("zimmet")[0]["bitis"], self.d.satirlar("kira")[0]["durum"], self.d.bul("arac", a)["durum"], len(self.d.satirlar("kira_odeme"))), (g(0), "Bitti", "İade edildi", 2))
        self.assertEqual([u for u in self.uy() if u["tip"] != "Kira ödemesi"], [])

    def test_yenilenen_sozlesme(self):
        a, f = self.arac(sahiplik="Uzun dönem kiralık"), self.k("tedarikci", unvan="X")
        k = dict(arac_id=a, tedarikci_id=f, tur="Uzun dönem kiralama", durum="Devam ediyor", bedel_tipi="Aylık", aylik_bedel=1000)
        i = self.k("kira", baslangic=g(-300), bitis=g(10), **k)
        self.assertEqual(len(self.uy("Kira")), 1)
        self.k("kira", baslangic=g(10), bitis=g(400), **k)
        self.assertEqual(self.uy("Kira"), [])
        self.k("kira", id=i, durum="Bitti")

    def test_excel_esanlam(self):
        self.arac()
        S = [{"arac_id": "34 ABC 123", "tur": t, "tarih": g(-1), "tutar": 5} for t in ("OTOYOL GEÇİŞİ", "Para Yükleme", "Kaçak geçiş")]
        self.d.toplu("hgs", S, True)
        self.assertEqual([r["tur"] for r in self.d.satirlar("hgs")], ["Geçiş", "Yükleme", "İhlalli geçiş"])
        self.d.toplu("arac", [{"plaka": "34 B 1", "marka": "F", "yakit": "Motorin", "sahiplik": "Özmal"}], True)
        self.assertEqual((self.d.bul("arac", 2)["yakit"], self.d.bul("arac", 2)["sahiplik"]), ("Dizel", "Şirket malı"))

    def test_xlsx_baglanti_ve_alt_toplam(self):
        import zipfile, io as _io
        from cekirdek import xlsx_yaz, xlsx_oku
        v = xlsx_yaz([{"ad": "Özet", "sutunlar": [{"ad": "Konu"}], "satirlar": [[{"v": "HGS'ler", "git": 2}]], "suzgecsiz": 1},
                      {"ad": "HGS'ler", "sutunlar": [{"ad": "Ad"}, {"ad": "Tutar", "tip": "para"}], "satirlar": [["a", 10.5], ["b", None], ["c", 4]], "alt_toplam": [1]}])
        z = zipfile.ZipFile(_io.BytesIO(v))
        self.assertIn("location=\"'HGS''ler'!A1\"", z.read("xl/worksheets/sheet1.xml").decode())
        self.assertIn("<f>SUBTOTAL(109,B2:B4)</f><v>14.5</v>", z.read("xl/worksheets/sheet2.xml").decode())
        self.assertEqual(len(xlsx_oku(v)), 2)

    def test_bagli_kart_silinmez(self):
        a = self.arac()
        self.k("gider", arac_id=a, tarih=g(0), tur="Yıkama", tutar=5)
        with self.assertRaises(Hata):
            self.d.sil("arac", [a])


if __name__ == "__main__":
    unittest.main()
