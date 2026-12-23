# -*- coding: utf-8 -*-
"""Filom çekirdeği: veri yapısı, kayıt işlemleri, türetilen bilgiler, hatırlatmalar, Excel, yedek."""
import calendar
import csv
import io
import json
import os
import re
import shutil
import sqlite3
import threading
import zipfile
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

SURUM = "1.2.0"


class Hata(Exception):
    """Kullanıcıya gösterilecek hata."""

    def __init__(self, mesaj, kod=""):
        super().__init__(mesaj)
        self.kod = kod


# ------------------------------------------------------------------ veri yapısı
Z = {"zorunlu": 1}


def A(ad, etiket, tip="metin", **k):
    return dict(ad=ad, etiket=etiket, tip=tip, **k)


def ARAC(**k):
    return A("arac_id", "Araç", "ref", tablo="arac", zorunlu=1, **k)


def SURUCU(etiket="Sürücü", **k):
    return A("surucu_id", etiket, "ref", tablo="surucu", **k)


def FIRMA(etiket="Tedarikçi", **k):
    return A("tedarikci_id", etiket, "ref", tablo="tedarikci", **k)


NOT = A("notlar", "Notlar", "uzun")
AKTIF_DISI = ("Satıldı", "İade edildi")
PARA_BIRIMI = ["TL", "EUR", "USD"]

SEMA = [
    dict(ad="arac", baslik="Araçlar", tekil="Araç", ikon="arac", liste=["plaka", "marka", "model", "yil", "sahiplik", "departman", "durum"],
         tekil_anahtar=["plaka"], alanlar=[
            A("plaka", "Plaka", "plaka", zorunlu=1, bolum="Araç kimliği"),
            A("marka", "Marka", "oner", zorunlu=1, secenek=["Fiat", "Ford", "Renault", "Volkswagen", "Toyota", "Peugeot", "Citroën", "Opel", "Hyundai", "Dacia", "Skoda", "Mercedes-Benz", "BMW", "Audi", "Iveco", "Isuzu", "Mitsubishi", "Nissan", "Togg"]),
            A("model", "Model", "oner"), A("yil", "Model yılı", "tam"),
            A("tip", "Araç tipi", "secim", secenek=["Otomobil", "SUV", "Hafif ticari", "Kamyonet / Pikap", "Panelvan", "Minibüs", "Kamyon", "Çekici", "Otobüs", "İş makinesi", "Motosiklet"], vars="Otomobil"),
            A("yakit", "Yakıt", "secim", secenek=["Dizel", "Benzin", "Benzin + LPG", "Hibrit", "Elektrik"], vars="Dizel"),
            A("vites", "Vites", "secim", secenek=["Manuel", "Otomatik"]),
            A("renk", "Renk", "oner"), A("sasi", "Şasi no"), A("motor_no", "Motor no"), A("ruhsat_no", "Ruhsat seri / no"),
            A("sahiplik", "Sahiplik", "secim", secenek=["Şirket malı", "Uzun dönem kiralık", "Kısa dönem kiralık", "Leasing"], zorunlu=1, vars="Şirket malı", bolum="Kullanım"),
            A("durum", "Durum", "secim", secenek=["Aktif", "Boşta", "Serviste", "Satıldı", "İade edildi"], zorunlu=1, vars="Aktif"),
            A("departman", "Departman", "oner"), A("lokasyon", "Lokasyon / Şantiye", "oner"), A("kullanim", "Kullanım amacı", "oner", secenek=["Makam", "Saha", "Satış", "Havuz", "Servis", "Lojistik"]),
            A("km", "Km (karttaki son okuma)", "tam", ipucu="Yakıt, bakım, zimmet ve km girişleri bunu kendiliğinden ileri taşır."), A("km_tarih", "Km okuma tarihi", "tarih"),
            A("alim_tarihi", "Alım tarihi", "tarih", bolum="Alım / satış"), A("alim_bedeli", "Alım bedeli", "para"), FIRMA("Alındığı firma"),
            A("satis_tarihi", "Satış / iade tarihi", "tarih"), A("satis_bedeli", "Satış bedeli", "para"),
            A("muayene_bitis", "Muayene geçerlilik", "tarih", bolum="Takip bilgileri"), A("egzoz_bitis", "Egzoz emisyon geçerlilik", "tarih"),
            A("bakim_km", "Sonraki bakım km", "tam"), A("bakim_tarih", "Sonraki bakım tarihi", "tarih"),
            A("bakim_aralik_km", "Bakım aralığı (km)", "tam", vars=15000), A("bakim_aralik_ay", "Bakım aralığı (ay)", "tam", vars=12),
            A("hgs_no", "HGS etiket no"), A("tasit_tanima", "Taşıt tanıma / yakıt kartı no"), A("takip_cihazi", "Araç takip cihazı"), NOT]),
    dict(ad="surucu", baslik="Sürücüler", tekil="Sürücü", ikon="surucu", liste=["ad", "sicil", "departman", "gorev", "telefon", "ehliyet_sinif", "ehliyet_bitis", "durum"],
         tekil_anahtar=["ad"], alanlar=[
            A("ad", "Ad soyad", zorunlu=1, bolum="Kişi"), A("sicil", "Sicil no"), A("departman", "Departman", "oner"), A("gorev", "Görev", "oner"),
            A("telefon", "Telefon"), A("eposta", "E-posta"),
            A("durum", "Durum", "secim", secenek=["Aktif", "Ayrıldı"], vars="Aktif", zorunlu=1),
            A("ehliyet_sinif", "Ehliyet sınıfı", "oner", secenek=["B", "BE", "C", "CE", "D", "A2"], bolum="Belgeler"), A("ehliyet_bitis", "Ehliyet geçerlilik", "tarih"),
            A("src_bitis", "SRC belgesi geçerlilik", "tarih"), A("psiko_bitis", "Psikoteknik geçerlilik", "tarih"), NOT]),
    dict(ad="zimmet", baslik="Zimmetler", tekil="Zimmet", ikon="zimmet", kod="ZMT", tarih="baslangic", liste=["no", "arac_id", "surucu_id", "baslangic", "bitis", "teslim_km", "iade_km"], alanlar=[
            A("no", "Belge no", "kod"), ARAC(bolum="Teslim"), SURUCU("Teslim alan", zorunlu=1), A("baslangic", "Teslim tarihi", "tarih", zorunlu=1, vars="bugun"), A("teslim_km", "Teslim km", "tam"),
            A("yakit_seviye", "Yakıt seviyesi", "secim", secenek=["Boş", "1/4", "1/2", "3/4", "Dolu"]), A("aksesuar", "Teslim edilenler", "uzun", vars="Ruhsat, trafik sigortası poliçesi, yedek anahtar, stepne, ilk yardım çantası, yangın tüpü, reflektör"),
            A("hasar_notu", "Teslim anındaki hasar / çizik notu", "uzun"),
            A("bitis", "İade tarihi", "tarih", bolum="İade"), A("iade_km", "İade km", "tam"), A("iade_notu", "İade notu", "uzun"), NOT]),
    dict(ad="km", baslik="Km okumaları", tekil="Km okuması", ikon="km", tarih="tarih", liste=["tarih", "arac_id", "km", "notlar"], tekil_anahtar=["arac_id", "tarih", "km"], alanlar=[
            ARAC(), A("tarih", "Tarih", "tarih", zorunlu=1, vars="bugun"), A("km", "Km", "tam", zorunlu=1), NOT]),
    dict(ad="talep", baslik="Araç talepleri", tekil="Araç talebi", ikon="talep", kod="TLP", tarih="tarih", liste=["no", "tarih", "baslik", "tur", "adet", "talep_eden", "departman", "ihtiyac_tarihi", "butce", "durum"], alanlar=[
            A("no", "Talep no", "kod"), A("baslik", "Talep başlığı", zorunlu=1, bolum="Talep"), A("tarih", "Talep tarihi", "tarih", zorunlu=1, vars="bugun"),
            A("tur", "Tedarik şekli", "secim", secenek=["Satın alma", "Uzun dönem kiralama", "Kısa dönem kiralama", "Karar verilecek"], zorunlu=1, vars="Karar verilecek"),
            A("durum", "Durum", "secim", secenek=["Yeni", "Teklif toplanıyor", "Onayda", "Onaylandı", "Sipariş verildi", "Teslim alındı", "Reddedildi"], zorunlu=1, vars="Yeni"),
            A("oncelik", "Öncelik", "secim", secenek=["Normal", "Yüksek", "Acil"], vars="Normal"),
            A("talep_eden", "Talep eden", "oner"), A("departman", "Departman", "oner"), A("adet", "Adet", "tam", vars=1), A("ihtiyac_tarihi", "İhtiyaç tarihi", "tarih"),
            A("butce", "Bütçe (toplam, TL)", "para"), A("ozellik", "İstenen özellikler", "uzun"), A("gerekce", "Gerekçe", "uzun"),
            A("onaylayan", "Onaylayan", "oner", bolum="Karar"), A("onay_tarihi", "Onay tarihi", "tarih"), A("karar_notu", "Karar notu", "uzun")]),
    dict(ad="teklif", baslik="Teklifler", tekil="Teklif", ikon="teklif", kod="TKF", tarih="tarih", liste=["no", "tarih", "talep_id", "tedarikci_id", "tur", "arac_tanim", "birim_fiyat", "para_birimi", "teslim_gun", "gecerlilik", "secildi"], alanlar=[
            A("no", "Teklif no", "kod"), A("talep_id", "Talep", "ref", tablo="talep", zorunlu=1, bolum="Teklif"), FIRMA(zorunlu=1), A("tarih", "Teklif tarihi", "tarih", zorunlu=1, vars="bugun"), A("gecerlilik", "Geçerlilik tarihi", "tarih"),
            A("tur", "Teklif türü", "secim", secenek=["Satın alma", "Kiralama"], zorunlu=1, vars="Kiralama"), A("arac_tanim", "Teklif edilen araç", zorunlu=1, ipucu="Marka, model, donanım"), A("yil", "Model yılı", "tam"), A("adet", "Adet", "tam", vars=1),
            A("birim_fiyat", "Birim fiyat", "para", zorunlu=1, ipucu="Satın almada anahtar teslim araç bedeli, kiralamada araç başı aylık bedel (KDV hariç)", bolum="Fiyat ve koşullar"), A("para_birimi", "Para birimi", "secim", secenek=PARA_BIRIMI, vars="TL"), A("kur", "Kur", "sayi", vars=1),
            A("kdv", "KDV %", "sayi", vars=20, ipucu="Satın alma fiyatı vergiler dahilse 0 yazın"), A("sure_ay", "Kira süresi (ay)", "tam"), A("artis", "Yıllık artış %", "sayi"), A("km_limit", "Yıllık km limiti", "tam"), A("asim_ucreti", "Km aşım ücreti (TL/km)", "para"),
            A("teslim_gun", "Teslim süresi (gün)", "tam"), A("odeme_vadesi", "Ödeme vadesi (gün)", "tam"),
            A("bakim_dahil", "Bakım dahil", "evet"), A("lastik_dahil", "Lastik dahil", "evet"), A("sigorta_dahil", "Kasko / sigorta dahil", "evet"), A("ikame_dahil", "İkame araç dahil", "evet"),
            A("secildi", "Seçilen teklif", "evet"), NOT]),
    dict(ad="kira", baslik="Kira sözleşmeleri", tekil="Kira sözleşmesi", ikon="kira", kod="KRS", tarih="baslangic", liste=["no", "arac_id", "tedarikci_id", "tur", "baslangic", "bitis", "aylik_bedel", "para_birimi", "km_limit", "durum"], alanlar=[
            A("no", "Kayıt no", "kod"), ARAC(bolum="Sözleşme"), FIRMA("Kiralama firması", zorunlu=1), A("sozlesme_no", "Firma sözleşme no"),
            A("tur", "Sözleşme türü", "secim", secenek=["Uzun dönem kiralama", "Kısa dönem kiralama", "Leasing"], zorunlu=1, vars="Uzun dönem kiralama"), A("durum", "Durum", "secim", secenek=["Devam ediyor", "Bitti", "İptal"], zorunlu=1, vars="Devam ediyor"),
            A("baslangic", "Başlangıç", "tarih", zorunlu=1, vars="bugun"), A("bitis", "Bitiş", "tarih", zorunlu=1), A("bildirim_gun", "Bitişten kaç gün önce uyarılsın", "tam", vars=60),
            A("bedel_tipi", "Bedel tipi", "secim", secenek=["Aylık", "Toplam (tek ödeme)"], zorunlu=1, vars="Aylık", bolum="Ödeme"), A("aylik_bedel", "Bedel (KDV hariç)", "para", zorunlu=1), A("para_birimi", "Para birimi", "secim", secenek=PARA_BIRIMI, vars="TL"), A("kur", "Kur (TL karşılığı)", "sayi", vars=1),
            A("kdv", "KDV %", "sayi", vars=20), A("artis", "12 ayda bir artış %", "sayi"), A("odeme_gunu", "Ödeme günü (ayın kaçı)", "tam", vars=5), A("depozito", "Depozito", "para"), A("gecmis_odendi", "Geçmiş dönemler ödenmiş sayılsın", "evet", vars=1),
            A("baslangic_km", "Başlangıç km", "tam", bolum="Kullanım koşulları"), A("km_limit", "Yıllık km limiti", "tam"), A("asim_ucreti", "Km aşım ücreti (TL/km, KDV hariç)", "para"), A("erken_iade", "Erken iade koşulu"),
            A("bakim_dahil", "Bakım dahil", "evet"), A("lastik_dahil", "Lastik dahil", "evet"), A("sigorta_dahil", "Kasko / sigorta dahil", "evet"), A("ikame_dahil", "İkame araç dahil", "evet"), NOT]),
    dict(ad="kira_odeme", baslik="Kira ödemeleri", tekil="Kira ödemesi", ikon="odeme", tarih="vade", liste=["vade", "kira_id", "arac_id", "donem", "tutar", "kdv", "fatura_no", "odeme_tarihi"], alanlar=[
            A("kira_id", "Sözleşme", "ref", tablo="kira", zorunlu=1), ARAC(), A("donem", "Dönem (yıl-ay)"), A("vade", "Vade", "tarih", zorunlu=1), A("tutar", "Tutar (KDV hariç, TL)", "para", zorunlu=1), A("kdv", "KDV %", "sayi", vars=20),
            A("fatura_no", "Fatura no"), A("odeme_tarihi", "Ödeme tarihi", "tarih"), NOT]),
    dict(ad="police", baslik="Sigorta ve kasko", tekil="Poliçe", ikon="sigorta", tarih="baslangic", maliyet="Sigorta", liste=["arac_id", "tur", "sirket", "police_no", "baslangic", "bitis", "tutar"], tekil_anahtar=["arac_id", "tur", "baslangic"], alanlar=[
            ARAC(), A("tur", "Poliçe türü", "secim", secenek=["Zorunlu trafik", "Kasko", "İhtiyari mali mesuliyet", "Koltuk ferdi kaza", "Yol yardım", "Diğer"], zorunlu=1, vars="Zorunlu trafik"),
            A("sirket", "Sigorta şirketi", "oner"), FIRMA("Acente"), A("police_no", "Poliçe no"), A("baslangic", "Başlangıç", "tarih", zorunlu=1, vars="bugun"), A("bitis", "Bitiş", "tarih", zorunlu=1), A("tutar", "Prim (toplam)", "para"), A("teminat", "Teminat / muafiyet"), NOT]),
    dict(ad="muayene", baslik="Muayene ve egzoz", tekil="Muayene", ikon="muayene", tarih="tarih", maliyet="Muayene", liste=["tarih", "arac_id", "tur", "sonuc", "gecerlilik", "istasyon", "tutar"], tekil_anahtar=["arac_id", "tur", "tarih"], alanlar=[
            ARAC(), A("tur", "Tür", "secim", secenek=["Araç muayenesi", "Egzoz emisyon", "Takograf"], zorunlu=1, vars="Araç muayenesi"), A("tarih", "Tarih", "tarih", zorunlu=1, vars="bugun"), A("sonuc", "Sonuç", "secim", secenek=["Geçti", "Hafif kusurlu", "Kaldı"], vars="Geçti"),
            A("gecerlilik", "Geçerlilik bitişi", "tarih", zorunlu=1), A("istasyon", "İstasyon", "oner"), A("km", "Km", "tam"), A("tutar", "Tutar", "para"), NOT]),
    dict(ad="bakim", baslik="Bakım ve onarım", tekil="Bakım kaydı", ikon="bakim", kod="BKM", tarih="tarih", maliyet="Bakım", liste=["no", "tarih", "arac_id", "tur", "islem", "tedarikci_id", "km", "tutar", "cikis"], tekil_anahtar=["arac_id", "tarih", "tur", "tutar"], alanlar=[
            A("no", "İş no", "kod"), ARAC(bolum="Bakım"), A("tarih", "Servise giriş", "tarih", zorunlu=1, vars="bugun"), A("cikis", "Servisten çıkış", "tarih"), A("tur", "Tür", "secim", secenek=["Periyodik bakım", "Arıza / onarım", "Hasar onarımı", "Fren", "Akü", "Klima", "Elektrik", "Diğer"], zorunlu=1, vars="Periyodik bakım"),
            FIRMA("Servis"), A("km", "Km", "tam"), A("islem", "Yapılan işlemler", "uzun"),
            A("parca", "Parça tutarı", "para", bolum="Tutar"), A("iscilik", "İşçilik tutarı", "para"), A("tutar", "Toplam (KDV dahil)", "para"), A("fatura_no", "Fatura no"), A("garanti", "Garanti kapsamında", "evet"),
            A("sonraki_km", "Sonraki bakım km", "tam", bolum="Sonraki bakım"), A("sonraki_tarih", "Sonraki bakım tarihi", "tarih"), NOT]),
    dict(ad="lastik", baslik="Lastikler", tekil="Lastik takımı", ikon="lastik", tarih="takilma_tarihi", maliyet="Lastik", liste=["arac_id", "mevsim", "marka", "ebat", "adet", "durum", "takilma_tarihi", "takilma_km", "depo", "tutar"], alanlar=[
            ARAC(), A("mevsim", "Mevsim", "secim", secenek=["Yaz", "Kış", "4 mevsim"], zorunlu=1, vars="Kış"), A("durum", "Durum", "secim", secenek=["Takılı", "Depoda", "Hurda"], zorunlu=1, vars="Takılı"), A("marka", "Lastik markası", "oner"), A("ebat", "Ebat", "oner"), A("adet", "Adet", "tam", vars=4), A("dot", "Üretim (hafta/yıl)"),
            A("takilma_tarihi", "Alım / takılma tarihi", "tarih", vars="bugun"), A("takilma_km", "Takılma km", "tam"), A("dis", "Diş derinliği (mm)", "sayi"), A("depo", "Depo / lastik oteli", "oner"), FIRMA("Lastikçi"), A("tutar", "Tutar (KDV dahil)", "para"), NOT]),
    dict(ad="yakit", baslik="Yakıt", tekil="Yakıt alımı", ikon="yakit", tarih="tarih", maliyet="Yakıt", liste=["tarih", "arac_id", "surucu_id", "km", "litre", "birim_fiyat", "tutar", "istasyon", "fis_no"], tekil_anahtar=["arac_id", "tarih", "litre", "tutar"], alanlar=[
            ARAC(), A("tarih", "Tarih", "tarih", zorunlu=1, vars="bugun"), A("km", "Km", "tam"), A("litre", "Litre / kWh", "sayi"), A("birim_fiyat", "Birim fiyat", "sayi"), A("tutar", "Tutar (KDV dahil)", "para", zorunlu=1), A("dolu", "Depo tam dolduruldu", "evet", vars=1),
            A("istasyon", "İstasyon / firma", "oner"), A("sehir", "Şehir", "oner"), A("fis_no", "Fiş / fatura no"), SURUCU(ipucu="Boş bırakılırsa o tarihteki zimmet sahibi yazılır"), NOT]),
    dict(ad="hgs", baslik="HGS hareketleri", tekil="HGS hareketi", ikon="hgs", tarih="tarih", maliyet="HGS", liste=["tarih", "saat", "arac_id", "tur", "yer", "tutar", "odeme_tarihi"], tekil_anahtar=["arac_id", "tarih", "saat", "tur", "yer", "tutar"], alanlar=[
            ARAC(), A("tur", "Hareket türü", "secim", secenek=["Geçiş", "Yükleme", "Bakiye tespiti", "İhlalli geçiş"], zorunlu=1, vars="Geçiş", ipucu="Bakiye tespiti: bankadan gördüğünüz güncel bakiyeyi yazarsınız, hesap oradan devam eder."), A("tarih", "Tarih", "tarih", zorunlu=1, vars="bugun"), A("saat", "Saat"),
            A("tutar", "Tutar", "para", zorunlu=1), A("yer", "Gişe / güzergâh", "oner"), A("odeme_tarihi", "İhlal ödeme tarihi", "tarih", ipucu="Yalnız ihlalli geçişlerde"), NOT]),
    dict(ad="ceza", baslik="Trafik cezaları", tekil="Trafik cezası", ikon="ceza", tarih="tarih", maliyet="Ceza", liste=["tarih", "arac_id", "surucu_id", "tur", "tutanak_no", "teblig_tarihi", "tutar", "odeme_tarihi", "rucu"], tekil_anahtar=["arac_id", "tarih", "tutanak_no", "tutar"], alanlar=[
            ARAC(bolum="Ceza"), A("tarih", "Ceza tarihi", "tarih", zorunlu=1, vars="bugun"), A("saat", "Saat"), SURUCU(ipucu="Boş bırakılırsa ceza tarihindeki zimmet sahibi yazılır"), A("tur", "Ceza türü", "oner", secenek=["Hız ihlali", "Kırmızı ışık", "Hatalı park", "Emniyet kemeri", "Cep telefonu", "Şerit ihlali", "Muayenesiz araç", "Kış lastiği", "Diğer"]), A("tutanak_no", "Tutanak seri / no"), A("yer", "Yer"),
            A("tutar", "Ceza tutarı", "para", zorunlu=1, bolum="Ödeme"), A("teblig_tarihi", "Tebliğ tarihi", "tarih"), A("odeme_tarihi", "Ödeme tarihi", "tarih"), A("odenen", "Ödenen tutar", "para"), A("itiraz", "İtiraz edildi", "evet"),
            A("rucu", "Kim karşılıyor", "secim", secenek=["Şirket", "Sürücüden tahsil edilecek", "Sürücüden tahsil edildi"], vars="Şirket"), NOT]),
    dict(ad="hasar", baslik="Kaza ve hasar", tekil="Hasar dosyası", ikon="hasar", kod="HSR", tarih="tarih", maliyet="Hasar", tutar="sirket_payi", liste=["no", "tarih", "arac_id", "surucu_id", "tur", "dosya_no", "hasar_tutari", "sigorta_odeme", "sirket_payi", "durum"], alanlar=[
            A("no", "Dosya no", "kod"), ARAC(bolum="Olay"), A("tarih", "Olay tarihi", "tarih", zorunlu=1, vars="bugun"), SURUCU(), A("tur", "Olay türü", "secim", secenek=["Çift taraflı kaza", "Tek taraflı kaza", "Park halinde hasar", "Cam", "Hırsızlık", "Doğal afet", "Diğer"], vars="Çift taraflı kaza"), A("yer", "Yer"), A("karsi_plaka", "Karşı araç plakası"), A("kusur", "Kusur oranımız %", "sayi"), A("aciklama", "Açıklama", "uzun"),
            A("durum", "Dosya durumu", "secim", secenek=["Açık", "Ekspertizde", "Onarımda", "Kapandı"], zorunlu=1, vars="Açık", bolum="Sigorta ve tutar"), A("sirket", "Sigorta şirketi", "oner"), A("dosya_no", "Hasar dosya no"), A("hasar_tutari", "Hasar tutarı", "para"), A("sigorta_odeme", "Sigortanın karşıladığı", "para"), A("sirket_payi", "Şirkete maliyeti", "para"), A("deger_kaybi", "Değer kaybı alacağı", "para"), A("ikame", "İkame araç", "metin"), NOT]),
    dict(ad="vergi", baslik="MTV", tekil="MTV taksiti", ikon="vergi", maliyet="MTV", tarih="odeme_tarihi", liste=["yil", "taksit", "arac_id", "tutar", "odeme_tarihi"], tekil_anahtar=["arac_id", "yil", "taksit"], alanlar=[
            ARAC(), A("yil", "Yıl", "tam", zorunlu=1, vars="yil"), A("taksit", "Taksit", "secim", secenek=["1. taksit (Ocak)", "2. taksit (Temmuz)"], zorunlu=1, vars="1. taksit (Ocak)"), A("tutar", "Tutar", "para", zorunlu=1), A("odeme_tarihi", "Ödeme tarihi", "tarih"), NOT]),
    dict(ad="gider", baslik="Diğer giderler", tekil="Gider", ikon="gider", tarih="tarih", maliyet="Diğer", liste=["tarih", "arac_id", "tur", "aciklama", "tedarikci_id", "fatura_no", "tutar"], tekil_anahtar=["arac_id", "tarih", "tur", "tutar"], alanlar=[
            ARAC(), A("tarih", "Tarih", "tarih", zorunlu=1, vars="bugun"), A("tur", "Gider türü", "oner", secenek=["Otopark", "Yıkama", "Çekici", "Kısa süreli kiralama", "Aksesuar", "Noter / tescil", "Araç takip", "Köprü / feribot", "Diğer"], zorunlu=1), A("aciklama", "Açıklama"), FIRMA(), A("fatura_no", "Fatura no"), A("tutar", "Tutar (KDV dahil)", "para", zorunlu=1), NOT]),
    dict(ad="gorev", baslik="Yapılacaklar", tekil="Yapılacak", ikon="gorev", tarih="tarih", liste=["tamam", "tarih", "baslik", "arac_id", "oncelik"], alanlar=[
            A("baslik", "Ne yapılacak", zorunlu=1), A("tarih", "Tarih", "tarih", vars="bugun"), A("arac_id", "Araç", "ref", tablo="arac"), A("oncelik", "Öncelik", "secim", secenek=["Normal", "Yüksek"], vars="Normal"), A("tamam", "Tamamlandı", "evet"), NOT]),
    dict(ad="tedarikci", baslik="Tedarikçiler", tekil="Tedarikçi", ikon="firma", liste=["unvan", "tur", "yetkili", "telefon", "eposta", "puan"], tekil_anahtar=["unvan"], alanlar=[
            A("unvan", "Ünvan", zorunlu=1), A("tur", "Tür", "secim", secenek=["Kiralama firması", "Bayi / galeri", "Servis", "Sigorta acentesi", "Akaryakıt", "Lastikçi", "Diğer"], vars="Diğer"), A("yetkili", "Yetkili"), A("telefon", "Telefon"), A("eposta", "E-posta"), A("vergi_no", "Vergi dairesi / no"), A("adres", "Adres", "uzun"), A("puan", "Değerlendirme (1-5)", "tam"), NOT]),
    dict(ad="senaryo", baslik="Senaryolar", tekil="Senaryo", ikon="hesap", gizli=1, liste=["ad"], alanlar=[A("ad", "Ad", zorunlu=1), A("veri", "Veri", "uzun")]),
    dict(ad="ek", baslik="Evraklar", tekil="Evrak", ikon="ek", gizli=1, liste=["ad"], alanlar=[A("tablo", "Tablo"), A("kayit_id", "Kayıt", "tam"), A("ad", "Ad"), A("dosya", "Dosya"), A("boyut", "Boyut", "tam"), A("tur", "Tür")]),
]
IKINCIL = {
    "arac": "vites renk motor_no ruhsat_no lokasyon kullanim satis_tarihi satis_bedeli egzoz_bitis bakim_km bakim_tarih bakim_aralik_km bakim_aralik_ay tasit_tanima takip_cihazi km_tarih",
    "surucu": "gorev eposta src_bitis psiko_bitis", "zimmet": "bitis iade_km iade_notu", "talep": "onaylayan onay_tarihi karar_notu",
    "teklif": "yil para_birimi kur kdv secildi", "kira": "bildirim_gun bedel_tipi para_birimi kur depozito erken_iade", "kira_odeme": "donem",
    "police": "tedarikci_id teminat", "muayene": "km istasyon", "bakim": "cikis parca iscilik garanti", "lastik": "adet dot dis tedarikci_id",
    "yakit": "istasyon sehir fis_no surucu_id", "ceza": "saat yer itiraz", "hasar": "karsi_plaka kusur deger_kaybi ikame", "gider": "tedarikci_id fatura_no",
    "tedarikci": "vergi_no adres puan", "gorev": "oncelik"}
for _t in SEMA:
    for _a in _t["alanlar"]:
        if _a["ad"] in IKINCIL.get(_t["ad"], "").split() or _a["ad"] == "notlar":
            _a["ikincil"] = 1
TABLO = {t["ad"]: t for t in SEMA}
ALAN = {t["ad"]: {a["ad"]: a for a in t["alanlar"]} for t in SEMA}

VARSAYILAN_AYAR = {
    "firma": "", "yonetici": "", "tema": "acik", "yazi": "normal",
    "gun_muayene": 30, "gun_sigorta": 30, "gun_kira": 60, "gun_kira_odeme": 7, "gun_ceza": 15, "gun_bakim": 15, "km_bakim": 1000,
    "gun_mtv": 30, "gun_belge": 30, "gun_teklif": 5, "gun_gorev": 3, "hgs_alt": 250,
    "ceza_indirim_gun": 30, "ceza_indirim_oran": 25, "hgs_cezasiz_gun": 15, "kis_bas": "11-15", "kis_bit": "04-15",
    "bildirim": 1, "ek_yedek": "", "tuketim_esik": 30,
}

# ------------------------------------------------------------------ yardımcılar
_TR = str.maketrans("çğıöşüâîûÇĞİIÖŞÜÂÎÛ", "cgiosuaiucgiiosuaiu")


def sade(s):
    return re.sub(r"\s+", " ", str(s if s is not None else "").translate(_TR).lower()).strip()


def plaka_duzelt(p):
    s = re.sub(r"[^0-9A-Z]", "", str(p or "").replace("ı", "I").replace("i", "I").upper().replace("İ", "I"))
    m = re.fullmatch(r"(\d{2})([A-Z]{1,3})(\d{2,5})", s)
    return " ".join(m.groups()) if m else s


def tarih_oku(v):
    """Excel seri no, ISO ya da gg.aa.yyyy biçimlerini (tarih, saat) olarak döndürür."""
    if v in (None, ""):
        return None, None
    if isinstance(v, (int, float)):
        if 20000 < v < 80000:
            d = datetime(1899, 12, 30) + timedelta(days=float(v))
            return d.strftime("%Y-%m-%d"), (d.strftime("%H:%M") if v % 1 else None)
        raise ValueError("tarih anlaşılamadı")
    s = str(v).strip()
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", s)
    if m:
        y, a, g = int(m[1]), int(m[2]), int(m[3])
    else:
        m = re.match(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{4}|\d{2})(?:[ \-]+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", s)
        if not m:
            if re.fullmatch(r"\d{5}([.,]\d+)?", s):
                return tarih_oku(float(s.replace(",", ".")))
            raise ValueError("tarih anlaşılamadı: " + s[:30])
        g, a, y = int(m[1]), int(m[2]), int(m[3])
        y += 2000 if y < 100 else 0
    saat = None
    if m[4]:
        saat = f"{int(m[4]):02d}:{m[5]}" + (f":{m[6]}" if m[6] and m[6] != "00" else "")
    return date(y, a, g).isoformat(), saat


def sayi_oku(v, ondalik=False):
    """ondalik=True: tek nokta ondalıktır (litre, kur, oran). False: 33.500 otuz üç bin beş yüzdür."""
    if v in (None, ""):
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (int, float)):
        return v
    s = re.sub(r"(?i)(tl|try|eur|usd|km|lt|litre|kwh|[₺€$%\s\u00a0])", "", str(v)).strip()
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s) and not (ondalik and s.count(".") == 1):
        s = s.replace(".", "")
    x = float(s)
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError("sayı anlaşılamadı")
    return x


# Excel'de başka adla gelen seçenekler: (tablo, alan) -> [(aranan, karşılığı)], ilk eşleşen geçerli
ESANLAM = {
    ("hgs", "tur"): [("ihlal", "İhlalli geçiş"), ("kacak", "İhlalli geçiş"), ("tespit", "Bakiye tespiti"), ("yukle", "Yükleme"), ("dolum", "Yükleme"), ("gecis", "Geçiş")],
    ("arac", "yakit"): [("lpg", "Benzin + LPG"), ("hibrit", "Hibrit"), ("hybrid", "Hibrit"), ("motorin", "Dizel"), ("mazot", "Dizel"), ("dizel", "Dizel"), ("diesel", "Dizel"), ("elektrik", "Elektrik"), ("benzin", "Benzin")],
    ("arac", "sahiplik"): [("leasing", "Leasing"), ("ozmal", "Şirket malı"), ("oz mal", "Şirket malı"), ("sirket", "Şirket malı"), ("kisa", "Kısa dönem kiralık"), ("kira", "Uzun dönem kiralık"), ("uzun", "Uzun dönem kiralık")],
    ("arac", "vites"): [("otomat", "Otomatik"), ("manuel", "Manuel"), ("duz", "Manuel")],
    ("arac", "tip"): [("binek", "Otomobil"), ("sedan", "Otomobil"), ("hatchback", "Otomobil"), ("suv", "SUV"), ("panelvan", "Panelvan"), ("pikap", "Kamyonet / Pikap"), ("pick", "Kamyonet / Pikap"), ("kamyonet", "Kamyonet / Pikap"), ("ticari", "Hafif ticari"), ("cekici", "Çekici"), ("kamyon", "Kamyon")],
    ("arac", "durum"): [("satil", "Satıldı"), ("iade", "İade edildi"), ("servis", "Serviste"), ("pasif", "Boşta"), ("bos", "Boşta"), ("aktif", "Aktif")],
    ("police", "tur"): [("kasko", "Kasko"), ("trafik", "Zorunlu trafik"), ("imm", "İhtiyari mali mesuliyet"), ("ihtiyari", "İhtiyari mali mesuliyet"), ("koltuk", "Koltuk ferdi kaza"), ("yardim", "Yol yardım")],
    ("muayene", "tur"): [("egzoz", "Egzoz emisyon"), ("takograf", "Takograf"), ("muayene", "Araç muayenesi")],
    ("bakim", "tur"): [("periyodik", "Periyodik bakım"), ("hasar", "Hasar onarımı"), ("ariza", "Arıza / onarım"), ("onarim", "Arıza / onarım")],
    ("surucu", "durum"): [("ayril", "Ayrıldı"), ("pasif", "Ayrıldı"), ("aktif", "Aktif"), ("calis", "Aktif")],
    ("vergi", "taksit"): [("1", "1. taksit (Ocak)"), ("ocak", "1. taksit (Ocak)"), ("2", "2. taksit (Temmuz)"), ("temmuz", "2. taksit (Temmuz)")],
}


def ay_adi(donem):
    a = ("Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık")
    return f"{a[int(donem[5:7]) - 1]} {donem[:4]}" if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", donem or "") else donem or ""


def ay_ekle(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def gun_fark(iso, bugun):
    return (date.fromisoformat(iso) - bugun).days


def tr_tarih(iso):
    return f"{iso[8:10]}.{iso[5:7]}.{iso[:4]}" if iso else ""


def para(x):
    return f"{x or 0:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".") + " TL"


def tam(x):
    return f"{int(round(x or 0)):,}".replace(",", ".")


EK_UZANTI = {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic", ".tif", ".tiff", ".doc", ".docx", ".xls", ".xlsx", ".csv", ".txt", ".rtf",
             ".ppt", ".pptx", ".zip", ".rar", ".eml", ".msg", ".odt", ".ods", ".mp4", ".xml", ".udf"}


# ------------------------------------------------------------------ veri deposu
class Depo:
    def __init__(self, klasor, ad="filom.db"):
        self.klasor = klasor
        self.yol = os.path.join(klasor, ad)
        self.ornek = ad != "filom.db"
        self.ekler = os.path.join(klasor, "ornek_ekler" if self.ornek else "ekler")
        self.yedekler = os.path.join(klasor, "yedekler")
        self.kilit = threading.RLock()
        for k in (klasor, self.ekler, self.yedekler):
            os.makedirs(k, exist_ok=True)
        self.kurtarma = ""
        self.ac()

    # ---- açılış
    def ac(self):
        try:
            self._baglan()
        except sqlite3.DatabaseError:
            self._onar()

    def _baglan(self):
        c = sqlite3.connect(self.yol, check_same_thread=False, isolation_level=None, timeout=15)
        try:
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA synchronous=FULL")
            if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("bozuk veritabanı")
            self.c = c
            self._semayi_kur()
        except Exception:
            c.close()
            raise

    def _onar(self):
        """Bozuk dosyayı kenara koyar, en yeni sağlam yedekle devam eder."""
        damga = datetime.now().strftime("%Y%m%d-%H%M%S")
        for son in ("", "-wal", "-shm"):
            if os.path.exists(self.yol + son):
                os.replace(self.yol + son, self.yol + f".bozuk-{damga}" + son)
        self.kurtarma = "Veri dosyası bozulmuştu; yedek bulunamadığı için boş dosyayla açıldı. Bozuk dosya veri klasöründe saklandı."
        if not self.ornek:
            for y in self.yedek_listesi():
                if y["ad"].endswith(".db"):
                    shutil.copy2(os.path.join(self.yedekler, y["ad"]), self.yol)
                    try:
                        self._baglan()
                        self.kurtarma = f"Veri dosyası bozulmuştu; {y['ad']} yedeğinden geri yüklendi."
                        return
                    except sqlite3.DatabaseError:
                        os.remove(self.yol)
        self._baglan()

    def _semayi_kur(self):
        for t in SEMA:
            self.c.execute(f'CREATE TABLE IF NOT EXISTS "{t["ad"]}"(id INTEGER PRIMARY KEY AUTOINCREMENT, eklendi TEXT, degisti TEXT, silindi TEXT)')
            var = {r["name"] for r in self.c.execute(f'PRAGMA table_info("{t["ad"]}")')}
            for a in t["alanlar"]:
                if a["ad"] not in var:
                    self.c.execute(f'ALTER TABLE "{t["ad"]}" ADD COLUMN "{a["ad"]}"')
        self.c.execute("CREATE TABLE IF NOT EXISTS gunluk(id INTEGER PRIMARY KEY, zaman TEXT, tablo TEXT, kayit_id INTEGER, islem TEXT, fark TEXT)")
        self.c.execute("CREATE INDEX IF NOT EXISTS gunluk_i ON gunluk(tablo,kayit_id)")
        self.c.execute("CREATE TABLE IF NOT EXISTS erteleme(anahtar TEXT PRIMARY KEY, tarih TEXT)")
        self.c.execute("CREATE TABLE IF NOT EXISTS ayar(ad TEXT PRIMARY KEY, deger TEXT)")

    def kapat(self):
        with self.kilit:
            self.c.close()

    class _Islem:
        def __init__(self, d):
            self.d = d

        def __enter__(self):
            self.d.kilit.acquire()
            self.ic = self.d.c.in_transaction
            if not self.ic:
                try:
                    self.d.c.execute("BEGIN IMMEDIATE")
                except BaseException:
                    self.d.kilit.release()
                    raise

        def __exit__(self, tip, *_):
            try:
                if not self.ic:
                    self.d.c.execute("ROLLBACK" if tip else "COMMIT")
            finally:
                self.d.kilit.release()

    def islem(self):
        return self._Islem(self)

    # ---- okuma
    def satirlar(self, tablo, silinen=False):
        if tablo not in TABLO:
            raise Hata("Bilinmeyen kayıt türü")
        with self.kilit:
            rs = self.c.execute(f'SELECT * FROM "{tablo}" WHERE silindi IS {"NOT " if silinen else ""}NULL ORDER BY id').fetchall()
        return [{k: r[k] for k in r.keys() if r[k] is not None} for r in rs]

    def bul(self, tablo, kid):
        if tablo not in TABLO:
            raise Hata("Bilinmeyen kayıt türü")
        r = self.c.execute(f'SELECT * FROM "{tablo}" WHERE id=?', (kid,)).fetchone()
        if not r:
            raise Hata("Kayıt bulunamadı")
        return dict(r)

    def ayarlar(self):
        a = dict(VARSAYILAN_AYAR)
        with self.kilit:
            for r in self.c.execute("SELECT * FROM ayar"):
                if r["ad"] in a:
                    a[r["ad"]] = json.loads(r["deger"])
        return a

    def ayar_yaz(self, d):
        with self.islem():
            for k, v in d.items():
                if k not in VARSAYILAN_AYAR:
                    continue
                if isinstance(VARSAYILAN_AYAR[k], int):
                    try:
                        v = max(0, int(float(v)))
                    except (TypeError, ValueError):
                        raise Hata("Ayarlarda sayı beklenen bir alan hatalı")
                elif k in ("kis_bas", "kis_bit"):
                    try:
                        date.fromisoformat("2024-" + str(v))
                    except ValueError:
                        raise Hata("Kış lastiği tarihi ay-gün biçiminde olmalı (ör. 11-15)")
                self.c.execute("INSERT OR REPLACE INTO ayar VALUES(?,?)", (k, json.dumps(v, ensure_ascii=False)))

    # ---- yazma
    def _gunluk(self, tablo, kid, islem, fark=None):
        self.c.execute("INSERT INTO gunluk(zaman,tablo,kayit_id,islem,fark) VALUES(?,?,?,?,?)",
                       (datetime.now().isoformat(" ", "seconds"), tablo, kid, islem, json.dumps(fark, ensure_ascii=False) if fark else None))

    def _yeni_no(self, t, yil):
        on = f"{t['kod']}-{yil}-"
        r = self.c.execute(f'SELECT no FROM "{t["ad"]}" WHERE no LIKE ?', (on + "%",)).fetchall()
        return on + f"{max([int(x[0][len(on):]) for x in r if x[0][len(on):].isdigit()] or [0]) + 1:04d}"

    def temizle(self, tablo, k):
        """Gelen değerleri alan tipine göre düzeltir."""
        out = {}
        for ad, v in k.items():
            a = ALAN[tablo].get(ad)
            if not a or a["tip"] == "kod":
                continue
            tip = a["tip"]
            if isinstance(v, str):
                v = v.strip()
            if tip == "evet":
                out[ad] = 1 if v in (1, True, "1", "true") or sade(v) in ("evet", "x", "var") else 0
                continue
            if v in (None, ""):
                out[ad] = None
                continue
            try:
                if tip == "tarih":
                    v = tarih_oku(v)[0]
                elif tip in ("para", "sayi"):
                    v = round(float(sayi_oku(v, tip == "sayi")), 4)
                elif tip == "tam":
                    v = int(round(sayi_oku(v)))
                elif tip == "ref":
                    v = int(v)
                elif tip == "plaka":
                    v = plaka_duzelt(v)
                else:
                    v = str(v)
            except (ValueError, TypeError, OverflowError):
                raise Hata(f"{a['etiket']}: “{str(v)[:40]}” anlaşılamadı")
            if tip in ("para", "sayi", "tam") and v < 0:
                raise Hata(f"{a['etiket']} eksi olamaz")
            if tip == "secim" and v not in a["secenek"]:
                es = [s for s in a["secenek"] if sade(s) == sade(v)] or [k for x, k in ESANLAM.get((tablo, ad), []) if x in sade(v)]
                if not es:
                    raise Hata(f"{a['etiket']}: “{v}” seçenekler arasında yok")
                v = es[0]
            out[ad] = v
        return out

    def zimmet_sahibi(self, arac_id, tarih):
        r = self.c.execute("SELECT surucu_id FROM zimmet WHERE silindi IS NULL AND arac_id=? AND baslangic<=? AND (bitis IS NULL OR bitis>=?) ORDER BY baslangic DESC,id DESC LIMIT 1",
                           (arac_id, tarih, tarih)).fetchone()
        return r[0] if r else None

    def _dogrula(self, tablo, y, kid, onay):
        t = TABLO[tablo]
        for a in t["alanlar"]:
            if a.get("zorunlu") and y.get(a["ad"]) in (None, ""):
                raise Hata(f"{a['etiket']} boş bırakılamaz")
            if a["tip"] == "ref" and y.get(a["ad"]):
                r = self.c.execute(f'SELECT silindi FROM "{a["tablo"]}" WHERE id=?', (y[a["ad"]],)).fetchone()
                if not r:
                    raise Hata(f"{a['etiket']} bulunamadı")
        for bas, bit, ne in (("baslangic", "bitis", "Bitiş"), ("tarih", "cikis", "Çıkış"), ("tarih", "odeme_tarihi", "Ödeme"), ("tarih", "gecerlilik", "Geçerlilik"), ("tarih", "teblig_tarihi", "Tebliğ")):
            if y.get(bas) and y.get(bit) and y[bit] < y[bas]:
                raise Hata(f"{ne} tarihi, {ALAN[tablo][bas]['etiket'].lower()} tarihinden önce olamaz")
        if tablo == "arac":
            if self.c.execute("SELECT 1 FROM arac WHERE silindi IS NULL AND plaka=? AND id<>?", (y["plaka"], kid or 0)).fetchone():
                raise Hata(f"{y['plaka']} plakalı araç zaten kayıtlı")
        if tablo == "vergi" and self.c.execute("SELECT 1 FROM vergi WHERE silindi IS NULL AND arac_id=? AND yil=? AND taksit=? AND id<>?", (y["arac_id"], y["yil"], y["taksit"], kid or 0)).fetchone():
            raise Hata("Bu aracın bu taksiti zaten kayıtlı")
        if tablo in ("kira", "teklif") and (y.get("para_birimi") or "TL") != "TL" and (y.get("kur") or 0) <= 1:
            raise Hata(f"{y['para_birimi']} için kuru yazın (1 {y['para_birimi']} kaç TL)")
        if tablo == "kira" and not 1 <= (y.get("odeme_gunu") or 5) <= 31:
            raise Hata("Ödeme günü 1 ile 31 arasında olmalı")
        if tablo == "zimmet":
            if y.get("iade_km") and y.get("teslim_km") and y["iade_km"] < y["teslim_km"]:
                raise Hata("İade km, teslim km'den küçük olamaz")
            cak = self.c.execute("SELECT z.*,s.ad FROM zimmet z LEFT JOIN surucu s ON s.id=z.surucu_id WHERE z.silindi IS NULL AND z.arac_id=? AND z.id<>? AND z.baslangic<=? AND (z.bitis IS NULL OR z.bitis>?)",
                                 (y["arac_id"], kid or 0, y.get("bitis") or "9999", y["baslangic"])).fetchall()
            # aynı gün iade + yeni teslim serbest (bitis > baslangic koşulu)
            for z in cak:
                if z["bitis"] is None and z["baslangic"] <= y["baslangic"] and len(cak) == 1:
                    if not onay:
                        raise Hata(f"Araç şu anda {z['ad']} üzerinde zimmetli ({tr_tarih(z['baslangic'])} tarihinden beri). Önceki zimmet {tr_tarih(y['baslangic'])} tarihiyle kapatılsın mı?", "onay")
                    self._yaz("zimmet", {"bitis": y["baslangic"], "iade_km": z["iade_km"] or y.get("teslim_km")}, z["id"])
                else:
                    raise Hata(f"Bu tarihlerde araç zaten {z['ad']} üzerinde zimmetli ({z['no']})")

    def _yaz(self, tablo, k, kid=None):
        simdi = datetime.now().isoformat(" ", "seconds")
        if kid:
            eski = self.bul(tablo, kid)
            fark = {a: [eski.get(a), v] for a, v in k.items() if eski.get(a) != v and not (v == 0 and eski.get(a) is None and ALAN[tablo][a]["tip"] == "evet")}
            if fark:
                self.c.execute(f'UPDATE "{tablo}" SET degisti=?,' + ",".join(f'"{a}"=?' for a in fark) + " WHERE id=?", [simdi] + [f[1] for f in fark.values()] + [kid])
                self._gunluk(tablo, kid, "Değiştirildi", fark)
            return kid
        k = {a: v for a, v in k.items() if v is not None}
        cur = self.c.execute(f'INSERT INTO "{tablo}"(eklendi,' + ",".join(f'"{a}"' for a in k) + ") VALUES(?" + ",?" * len(k) + ")", [simdi] + list(k.values()))
        self._gunluk(tablo, cur.lastrowid, "Eklendi")
        return cur.lastrowid

    def kaydet(self, tablo, kayit, onay=False):
        if tablo not in TABLO or tablo == "ek":
            raise Hata("Bilinmeyen kayıt türü")
        t = TABLO[tablo]
        with self.islem():
            kid = int(kayit["id"]) if kayit.get("id") else None
            k = self.temizle(tablo, kayit)
            eski = self.bul(tablo, kid) if kid else {}
            y = {**eski, **k}
            for h, (x, z) in {"yakit": ("litre", "birim_fiyat"), "bakim": ("parca", "iscilik")}.items():
                if tablo == h and y.get("tutar") is None and y.get(x) is not None and (y.get(z) is not None or h == "bakim"):
                    k["tutar"] = y["tutar"] = round(y[x] * y[z] if h == "yakit" else y[x] + (y.get(z) or 0), 2)
            if tablo == "yakit" and y.get("birim_fiyat") is None and y.get("litre") and y.get("tutar"):
                k["birim_fiyat"] = y["birim_fiyat"] = round(y["tutar"] / y["litre"], 2)
            if tablo == "arac" and y.get("km") is not None and y.get("km") != eski.get("km") and y.get("km_tarih") in (None, eski.get("km_tarih")):
                k["km_tarih"] = y["km_tarih"] = date.today().isoformat()  # tarihsiz km bugünkü okumadır
            if tablo == "hgs" and y.get("tur") == "Bakiye tespiti" and not y.get("saat"):
                k["saat"] = y["saat"] = datetime.now().strftime("%H:%M:%S") if y.get("tarih") == date.today().isoformat() else "23:59:59"  # o günkü geçişlerden sonra sayılsın
            self._dogrula(tablo, y, kid, onay)
            if tablo in ("yakit", "ceza", "hasar") and not y.get("surucu_id"):
                k["surucu_id"] = self.zimmet_sahibi(y["arac_id"], y["tarih"])
            if tablo == "kira_odeme" and not y.get("donem"):
                k["donem"] = y["vade"][:7]
            if t.get("kod") and not eski.get("no"):
                k["no"] = self._yeni_no(t, (y.get(t.get("tarih", "")) or date.today().isoformat())[:4])
            kid = self._yaz(tablo, k, kid)
            degisen = {tablo}
            if tablo == "zimmet":
                degisen.add("zimmet")
            if tablo == "kira":
                plan = ("arac_id", "baslangic", "bitis", "aylik_bedel", "bedel_tipi", "kur", "kdv", "artis", "odeme_gunu", "durum", "para_birimi")
                if not eski or any(eski.get(a) != y.get(a) for a in plan):
                    self.kira_plani(kid)
                degisen.add("kira_odeme")
            if tablo == "teklif":
                tl = self.bul("talep", y["talep_id"])
                if tl["durum"] == "Yeni":
                    self._yaz("talep", {"durum": "Teklif toplanıyor"}, tl["id"])
                    degisen.add("talep")
        return kid, degisen

    def kira_plani(self, kira_id):
        """Ödenmemiş ve faturası girilmemiş dönemleri sözleşmeye göre yeniden oluşturur; işlenmiş dönemlere dokunmaz."""
        k = self.bul("kira", kira_id)
        simdi = datetime.now().isoformat(" ", "seconds")
        self.c.execute("DELETE FROM kira_odeme WHERE kira_id=? AND odeme_tarihi IS NULL AND fatura_no IS NULL AND notlar IS NULL", (kira_id,))
        if k["durum"] == "İptal":
            return
        var = {r[0] for r in self.c.execute("SELECT donem FROM kira_odeme WHERE kira_id=? AND silindi IS NULL", (kira_id,))}
        bas, bit = date.fromisoformat(k["baslangic"]), date.fromisoformat(k["bitis"])
        kur = (k["kur"] or 1) if (k["para_birimi"] or "TL") != "TL" else 1
        bu_ay = date.today().replace(day=1)
        i = 0
        while i < 240:
            d = ay_ekle(bas, i)
            if k["durum"] == "Bitti" and d > date.today():  # biten sözleşmenin gelecek ayları ödenmez
                break
            if d >= bit and i:  # bitiş günü yeni dönem başlatmaz
                break
            donem = d.isoformat()[:7]
            gun = k["odeme_gunu"] or 5
            v = date(d.year, d.month, min(gun, calendar.monthrange(d.year, d.month)[1]))
            if v < d:  # ödeme günü dönem başından önceyse sonraki aya kalır
                a = ay_ekle(d.replace(day=1), 1)
                v = date(a.year, a.month, min(gun, calendar.monthrange(a.year, a.month)[1]))
            if donem not in var:
                tut = round(k["aylik_bedel"] * kur * (1 + (k["artis"] or 0) / 100) ** (i // 12), 2)
                od = v.isoformat() if k["gecmis_odendi"] and v < bu_ay else None
                self.c.execute("INSERT INTO kira_odeme(eklendi,kira_id,arac_id,donem,vade,tutar,kdv,odeme_tarihi) VALUES(?,?,?,?,?,?,?,?)",
                               (simdi, kira_id, k["arac_id"], donem, v.isoformat(), tut, k["kdv"] or 0, od))
            if k["bedel_tipi"] != "Aylık":
                break
            i += 1

    BAGLI = {"arac": [t["ad"] for t in SEMA if "arac_id" in ALAN[t["ad"]]], "surucu": ["zimmet", "yakit", "ceza", "hasar"], "talep": ["teklif"], "kira": ["kira_odeme"],
             "tedarikci": [t["ad"] for t in SEMA if "tedarikci_id" in ALAN[t["ad"]]]}

    def sil(self, tablo, idler):
        """Çöp kutusuna taşır. Sözleşme/talep silinince alt kayıtları da taşınır; başka kaydı olan kart silinmez."""
        degisen = {tablo}
        with self.islem():
            simdi = datetime.now().isoformat(" ", "microseconds")
            for kid in idler:
                self.bul(tablo, kid)
                for b in self.BAGLI.get(tablo, []):
                    n = self.c.execute(f'SELECT COUNT(*) FROM "{b}" WHERE silindi IS NULL AND {tablo}_id=?', (kid,)).fetchone()[0]
                    if not n:
                        continue
                    if tablo in ("kira", "talep"):
                        self.c.execute(f'UPDATE "{b}" SET silindi=? WHERE silindi IS NULL AND {tablo}_id=?', (simdi, kid))
                        degisen.add(b)
                    else:
                        raise Hata(f"Bu karta bağlı {n} adet “{TABLO[b]['baslik']}” kaydı var, silinemez. "
                                   + ("Araç elden çıktıysa durumunu “Satıldı” ya da “İade edildi” yapın." if tablo == "arac" else "Artık kullanılmıyorsa durumunu ya da notunu güncelleyin."))
                self.c.execute(f'UPDATE "{tablo}" SET silindi=? WHERE id=?', (simdi, kid))
                self._gunluk(tablo, kid, "Silindi")
        return degisen

    def geri_al(self, tablo, kid):
        degisen = {tablo}
        with self.islem():
            k = self.bul(tablo, kid)
            if not k["silindi"]:
                return degisen
            self._dogrula(tablo, k, kid, False)
            for b in self.BAGLI.get(tablo, []) if tablo in ("kira", "talep") else []:
                self.c.execute(f'UPDATE "{b}" SET silindi=NULL WHERE silindi=? AND {tablo}_id=?', (k["silindi"], kid))
                degisen.add(b)
            self.c.execute(f'UPDATE "{tablo}" SET silindi=NULL WHERE id=?', (kid,))
            self._gunluk(tablo, kid, "Geri alındı")
        return degisen

    def cop(self):
        out = []
        for t in SEMA:
            if t["ad"] != "senaryo":
                out += [{"tablo": t["ad"], **r} for r in self.satirlar(t["ad"], True)]
        return sorted(out, key=lambda r: r["silindi"], reverse=True)[:500]

    def gecmis(self, tablo, kid):
        with self.kilit:
            return [dict(zaman=r["zaman"], islem=r["islem"], fark=json.loads(r["fark"]) if r["fark"] else None)
                    for r in self.c.execute("SELECT * FROM gunluk WHERE tablo=? AND kayit_id=? ORDER BY id DESC LIMIT 100", (tablo, kid))]

    # ---- satınalma akışı
    def teklif_sec(self, teklif_id):
        with self.islem():
            tk = self.bul("teklif", teklif_id)
            for r in self.c.execute("SELECT id,secildi FROM teklif WHERE talep_id=? AND silindi IS NULL", (tk["talep_id"],)).fetchall():
                self._yaz("teklif", {"secildi": int(r["id"] == teklif_id)}, r["id"])
            if self.bul("talep", tk["talep_id"])["durum"] in ("Yeni", "Teklif toplanıyor"):
                self._yaz("talep", {"durum": "Onayda"}, tk["talep_id"])
        return {"teklif", "talep"}

    def teslim_al(self, d):
        """Seçilen tekliften araç kartlarını (kiralamada sözleşmeleri ve ödeme planını) oluşturur."""
        plakalar = [plaka_duzelt(p) for p in d.get("plakalar", []) if str(p).strip()]
        if not plakalar:
            raise Hata("En az bir plaka yazın")
        if len(set(plakalar)) != len(plakalar):
            raise Hata("Aynı plaka iki kez yazılmış")
        with self.islem():
            tk = self.bul("teklif", d["teklif_id"])
            tl = self.bul("talep", tk["talep_id"])
            bas = tarih_oku(d.get("tarih") or date.today().isoformat())[0]
            kira = tk["tur"] == "Kiralama"
            kelime = tk["arac_tanim"].split(None, 1)
            fiyat = tk["birim_fiyat"] * ((tk["kur"] or 1) if tk["para_birimi"] not in (None, "TL") else 1)
            ids = []
            for p in plakalar:
                a = {"plaka": p, "marka": kelime[0], "model": kelime[1] if len(kelime) > 1 else None, "yil": tk["yil"], "tip": d.get("tip") or "Otomobil", "yakit": d.get("yakit") or "Dizel",
                     "sahiplik": ("Kısa dönem kiralık" if tl["tur"] == "Kısa dönem kiralama" else "Uzun dönem kiralık") if kira else "Şirket malı", "durum": "Aktif", "departman": tl["departman"],
                     "km": sayi_oku(d.get("km")) or 0, "km_tarih": bas, "tedarikci_id": tk["tedarikci_id"], "bakim_aralik_km": 15000, "bakim_aralik_ay": 12, "alim_tarihi": bas}
                if not kira:
                    a["alim_bedeli"] = round(fiyat * (1 + (tk["kdv"] or 0) / 100), 2)
                aid, _ = self.kaydet("arac", a)
                ids.append(aid)
                if kira:
                    sure = tk["sure_ay"] or 12
                    self.kaydet("kira", {"arac_id": aid, "tedarikci_id": tk["tedarikci_id"], "tur": "Kısa dönem kiralama" if tl["tur"] == "Kısa dönem kiralama" else "Uzun dönem kiralama", "durum": "Devam ediyor",
                                         "baslangic": bas, "bitis": ay_ekle(date.fromisoformat(bas), sure).isoformat(), "bildirim_gun": 60, "bedel_tipi": "Aylık", "aylik_bedel": tk["birim_fiyat"], "para_birimi": tk["para_birimi"] or "TL",
                                         "kur": tk["kur"] or 1, "kdv": tk["kdv"], "artis": tk["artis"], "odeme_gunu": 5, "gecmis_odendi": 0, "baslangic_km": a["km"], "km_limit": tk["km_limit"], "asim_ucreti": tk["asim_ucreti"],
                                         "bakim_dahil": tk["bakim_dahil"], "lastik_dahil": tk["lastik_dahil"], "sigorta_dahil": tk["sigorta_dahil"], "ikame_dahil": tk["ikame_dahil"], "notlar": f"{tl['no']} / {tk['no']}"})
            self._yaz("talep", {"durum": "Teslim alındı"}, tl["id"])
        return ids, {"arac", "kira", "kira_odeme", "talep"}

    def filodan_cikar(self, d):
        """Aracı satıldı / iade edildi yapar; süren zimmetini ve kira sözleşmesini aynı tarihle kapatır."""
        with self.islem():
            a = self.bul("arac", d["id"])
            t = tarih_oku(d.get("tarih"))[0]
            if not t:
                raise Hata("Tarih yazın")
            if t > date.today().isoformat():
                raise Hata("Tarih bugünden sonra olamaz")
            km = self.temizle("arac", {"km": d.get("km")})["km"]
            for z in self.c.execute("SELECT * FROM zimmet WHERE silindi IS NULL AND arac_id=? AND bitis IS NULL", (a["id"],)).fetchall():
                self.kaydet("zimmet", {"id": z["id"], "bitis": t, "iade_km": km or z["iade_km"]})
            for k in self.c.execute("SELECT * FROM kira WHERE silindi IS NULL AND arac_id=? AND durum='Devam ediyor'", (a["id"],)).fetchall():
                self.kaydet("kira", {"id": k["id"], "durum": "Bitti", "bitis": min(k["bitis"], max(t, k["baslangic"]))})
            y = {"id": a["id"], "durum": "Satıldı" if d.get("tur") == "satis" else "İade edildi", "satis_tarihi": t}
            if d.get("tur") == "satis":
                y["satis_bedeli"] = d.get("bedel")
            if km:
                y.update(km=km, km_tarih=t)
            self.kaydet("arac", y)
        return {"arac", "zimmet", "kira", "kira_odeme"}

    # ---- toplu aktarma
    def toplu(self, tablo, satirlar, yaz=False, kart_ac=False):
        """Excel satırlarını denetler (yaz=False) ya da kaydeder. Her satır için durum döndürür."""
        if tablo not in TABLO or TABLO[tablo].get("gizli") or tablo == "kira_odeme":
            raise Hata("Bu tür için toplu aktarma yok")
        t, al = TABLO[tablo], ALAN[tablo]
        kart = {}
        for a in t["alanlar"]:
            if a["tip"] == "ref":
                ad = {"arac": "plaka", "surucu": "ad", "tedarikci": "unvan", "talep": "no", "kira": "no"}[a["tablo"]]
                kart[a["ad"]] = (ad, {(plaka_duzelt(r[ad]) if ad == "plaka" else sade(r[ad])): r["id"] for r in self.satirlar(a["tablo"]) if r.get(ad)})
        anahtar = t.get("tekil_anahtar")

        def anh(k):
            return tuple(sade(k.get(x)) if isinstance(k.get(x), str) else (round(float(k[x]), 2) if k.get(x) is not None else "") for x in anahtar)
        var = {anh(r): r["id"] for r in self.satirlar(tablo)} if anahtar else {}
        kart_mi = tablo in ("arac", "surucu", "tedarikci")
        sonuc, say, degisen, gorulen = [], {"yeni": 0, "guncel": 0, "tekrar": 0, "hata": 0}, {tablo}, {}
        geri = _Vazgec()
        try:
            with self.islem():
                for i, ham in enumerate(satirlar):
                    self.c.execute("SAVEPOINT satir")
                    try:
                        k, yeni_kart = {}, []
                        for ad, v in ham.items():
                            if ad not in al or v in (None, ""):
                                continue
                            a = al[ad]
                            if a["tip"] == "ref":
                                kad, m = kart[ad]
                                an = plaka_duzelt(v) if kad == "plaka" else sade(v)
                                if an not in m:
                                    if not (kart_ac and a["tablo"] in ("arac", "surucu", "tedarikci")):
                                        raise Hata(f"{a['etiket']} bulunamadı: {v}")
                                    yk = {kad: v}
                                    if a["tablo"] == "arac":
                                        yk.update(marka="Belirtilmedi", sahiplik="Şirket malı", durum="Aktif")
                                    m[an] = self.kaydet(a["tablo"], yk)[0]
                                    yeni_kart.append((m, an))
                                    degisen.add(a["tablo"])
                                k[ad] = m[an]
                            elif a["tip"] == "tarih":
                                try:
                                    k[ad], s = tarih_oku(v)
                                except ValueError:
                                    raise Hata(f"{a['etiket']}: “{str(v)[:30]}” tarih olarak anlaşılamadı")
                                if s and "saat" in al and not ham.get("saat"):
                                    k["saat"] = s
                            elif ad == "saat" and isinstance(v, (int, float)) and v < 1:
                                k[ad] = (datetime(2000, 1, 1) + timedelta(days=v)).strftime("%H:%M")
                            else:
                                k[ad] = v
                        k = self.temizle(tablo, k)
                        for a in t["alanlar"]:
                            if a["ad"] not in k and a.get("vars") not in (None, "bugun", "yil") and a["tip"] in ("secim", "evet"):
                                if not (kart_mi and anahtar and anh(k) in var):
                                    k[a["ad"]] = a["vars"]
                        an = anh(k) if anahtar else None
                        if an is not None and an in gorulen:
                            durum, mesaj = "tekrar", f"{gorulen[an]}. satırla aynı"
                        elif an is not None and an in var and not kart_mi:
                            durum, mesaj = "tekrar", "Zaten kayıtlı, atlanır"
                        elif an is not None and an in var:
                            self.kaydet(tablo, {**k, "id": var[an]})
                            durum, mesaj = "guncel", "Mevcut kart güncellenir"
                        else:
                            self.kaydet(tablo, k)
                            durum, mesaj = "yeni", ""
                        if an is not None:
                            gorulen.setdefault(an, i + 1)
                        self.c.execute("RELEASE satir")
                    except (Hata, ValueError, OverflowError) as e:
                        self.c.execute("ROLLBACK TO satir")
                        self.c.execute("RELEASE satir")
                        for m, an in yeni_kart:
                            m.pop(an, None)
                        durum, mesaj = "hata", str(e)
                    say[durum] += 1
                    sonuc.append([durum, mesaj])
                if not yaz:
                    raise geri
        except _Vazgec:
            pass
        return {"satirlar": sonuc, "sayi": say}, degisen

    # ---- evraklar
    def ek_ekle(self, tablo, kid, ad, veri):
        uz = os.path.splitext(ad)[1].lower()
        if uz not in EK_UZANTI:
            raise Hata(f"“{uz or 'uzantısız'}” türündeki dosyalar eklenemez")
        if not veri:
            raise Hata("Dosya boş")
        with self.islem():
            self.bul(tablo, kid)
            eid = self._yaz("ek", {"tablo": tablo, "kayit_id": kid, "ad": os.path.basename(ad.replace("\\", "/"))[:150], "boyut": len(veri)})
            dosya = f"{eid}{uz}"
            with open(os.path.join(self.ekler, dosya), "wb") as f:
                f.write(veri)
            self._yaz("ek", {"dosya": dosya}, eid)
        return eid

    def ek_yolu(self, eid):
        yol = os.path.join(self.ekler, os.path.basename(self.bul("ek", eid)["dosya"] or "-"))
        if not os.path.isfile(yol):
            raise Hata("Dosya bulunamadı")
        return yol

    # ---- yedek
    def yedek_al(self, tam_yedek=False, etiket=""):
        damga = datetime.now().strftime("%Y-%m-%d") if not (tam_yedek or etiket) else datetime.now().strftime("%Y-%m-%d_%H%M%S")
        hedef = os.path.join(self.yedekler, f"filom_{damga}{etiket}.db")
        gecici = hedef + ".tmp"
        with self.kilit:
            y = sqlite3.connect(gecici)
            try:
                self.c.backup(y)
            finally:
                y.close()
        if tam_yedek:
            hedef = hedef[:-3] + ".zip"
            with zipfile.ZipFile(hedef + ".tmp", "w", zipfile.ZIP_DEFLATED) as z:
                z.write(gecici, "filom.db")
                for f in os.listdir(self.ekler):
                    z.write(os.path.join(self.ekler, f), "ekler/" + f)
            os.remove(gecici)
            gecici = hedef + ".tmp"
        os.replace(gecici, hedef)
        gunluk = sorted(f for f in os.listdir(self.yedekler) if re.fullmatch(r"filom_\d{4}-\d\d-\d\d\.db", f))
        for f in gunluk[:-30]:
            os.remove(os.path.join(self.yedekler, f))
        ek = self.ayarlar()["ek_yedek"]
        if ek and os.path.isdir(ek):
            shutil.copy2(hedef, os.path.join(ek, os.path.basename(hedef)))
        return os.path.basename(hedef)

    def yedek_listesi(self):
        out = []
        for f in os.listdir(self.yedekler):
            if f.endswith((".db", ".zip")):
                s = os.stat(os.path.join(self.yedekler, f))
                out.append({"ad": f, "boyut": s.st_size, "tarih": datetime.fromtimestamp(s.st_mtime).isoformat(" ", "minutes")})
        return sorted(out, key=lambda x: x["tarih"], reverse=True)

    def yedekten_don(self, yol):
        """Yedeği denetler, şimdiki verinin yedeğini alır, sonra geri yükler."""
        gecici = self.yol + ".gelen"
        ekler = []
        zf = None
        try:
            if zipfile.is_zipfile(yol):
                zf = zipfile.ZipFile(yol)
                if "filom.db" not in zf.namelist():
                    raise Hata("Bu dosya bir Filom yedeği değil")
                with zf.open("filom.db") as a, open(gecici, "wb") as b:
                    shutil.copyfileobj(a, b)
                ekler = [n for n in zf.namelist() if re.fullmatch(r"ekler/\d+\.[a-z0-9]+", n)]
            else:
                shutil.copy2(yol, gecici)
            try:
                y = sqlite3.connect(gecici)
                try:
                    if y.execute("PRAGMA quick_check").fetchone()[0] != "ok" or not y.execute("SELECT 1 FROM sqlite_master WHERE name='arac'").fetchone():
                        raise sqlite3.DatabaseError
                    with self.kilit:
                        self.yedek_al(etiket="_geri-yukleme-oncesi")
                        y.backup(self.c)
                        self._semayi_kur()
                finally:
                    y.close()
            except sqlite3.DatabaseError:
                raise Hata("Bu dosya sağlam bir Filom yedeği değil")
            for n in ekler:
                with zf.open(n) as a, open(os.path.join(self.ekler, os.path.basename(n)), "wb") as b:
                    shutil.copyfileobj(a, b)
        finally:
            if zf:
                zf.close()
            if os.path.exists(gecici):
                os.remove(gecici)

    # ---- türetilen bilgiler ve hatırlatmalar
    def durum(self, bugun=None):
        bugun = bugun or date.today()
        with self.kilit:
            v = {t["ad"]: self.satirlar(t["ad"]) for t in SEMA}
            ert = {r["anahtar"]: r["tarih"] for r in self.c.execute("SELECT * FROM erteleme")}
        tur = turet(v, bugun)
        return v, tur, uyarilar(v, tur, self.ayarlar(), ert, bugun)


class _Vazgec(Exception):
    pass


def turet(v, bugun):
    b = bugun.isoformat()
    grup = {}
    for t in ("zimmet", "km", "yakit", "bakim", "muayene", "police", "hgs", "kira", "lastik"):
        g = grup[t] = {}
        for r in v[t]:
            g.setdefault(r["arac_id"], []).append(r)
    out = {}
    for a in v["arac"]:
        i, d = a["id"], {}
        G = {t: grup[t].get(i, []) for t in grup}
        ok = []  # km okumaları (tarih, km)
        if a.get("km") is not None:
            ok.append((a.get("km_tarih") or a["eklendi"][:10], a["km"]))
        for r in G["km"] + G["yakit"] + G["bakim"] + G["muayene"]:
            if r.get("km"):
                ok.append((r["tarih"], r["km"]))
        for r in G["zimmet"]:
            if r.get("teslim_km"):
                ok.append((r["baslangic"], r["teslim_km"]))
            if r.get("iade_km") and r.get("bitis"):
                ok.append((r["bitis"], r["iade_km"]))
        for r in G["kira"]:
            if r.get("baslangic_km") is not None:
                ok.append((r["baslangic"], r["baslangic_km"]))
        ok = sorted(x for x in ok if x[0] <= b)
        d["okumalar"] = ok
        if ok:
            d["km"], d["km_tarih"] = ok[-1][1], ok[-1][0]
            alt = (bugun - timedelta(days=180)).isoformat()
            son = [x for x in ok if x[0] >= alt]
            if len(son) > 1:
                gun = (date.fromisoformat(son[-1][0]) - date.fromisoformat(son[0][0])).days
                if gun >= 14 and son[-1][1] > son[0][1]:
                    d["gunluk_km"] = round((son[-1][1] - son[0][1]) / gun, 1)
        z = [r for r in G["zimmet"] if r["baslangic"] <= b and (not r.get("bitis") or r["bitis"] > b)]
        if z:
            z = max(z, key=lambda r: (r["baslangic"], r["id"]))
            d["surucu_id"], d["zimmet_id"] = z["surucu_id"], z["id"]
        gecti = [r for r in G["muayene"] if r.get("sonuc") != "Kaldı"]
        d["muayene"] = max([r["gecerlilik"] for r in gecti if r["tur"] == "Araç muayenesi"] + [a.get("muayene_bitis") or ""]) or None
        d["egzoz"] = max([r["gecerlilik"] for r in gecti if r["tur"] == "Egzoz emisyon"] + [a.get("egzoz_bitis") or ""]) or None
        for ad, pt in (("trafik", "Zorunlu trafik"), ("kasko", "Kasko")):
            d[ad] = max([r["bitis"] for r in G["police"] if r["tur"] == pt] + [""]) or None
        per = [r for r in G["bakim"] if r["tur"] == "Periyodik bakım" and (r.get("sonraki_km") or r.get("sonraki_tarih"))]
        if per:
            r = max(per, key=lambda r: (r["tarih"], r["id"]))
            d["bakim_km"], d["bakim_tarih"], d["bakim_son"] = r.get("sonraki_km"), r.get("sonraki_tarih"), r["tarih"]
        else:
            d["bakim_km"], d["bakim_tarih"] = a.get("bakim_km"), a.get("bakim_tarih")
        h = sorted(G["hgs"], key=lambda r: (r["tarih"], r.get("saat") or "", r["id"]))
        if any(r["tur"] in ("Yükleme", "Bakiye tespiti") for r in h):
            bak = 0
            for r in h:
                bak = r["tutar"] if r["tur"] == "Bakiye tespiti" else bak + r["tutar"] if r["tur"] == "Yükleme" else bak - r["tutar"] if r["tur"] == "Geçiş" else bak
            d["hgs"] = round(bak, 2)
        k = [r for r in G["kira"] if r["durum"] == "Devam ediyor" and r["baslangic"] <= b]
        if k:
            k = max(k, key=lambda r: r["bitis"])
            d["kira_id"], d["kira_bitis"] = k["id"], k["bitis"]
            if k.get("km_limit") and k.get("baslangic_km") is not None and d.get("km") is not None:
                bas, bit = date.fromisoformat(k["baslangic"]), date.fromisoformat(k["bitis"])
                top = max(1, (bit - bas).days)
                gec = max(1, min(top, (date.fromisoformat(d["km_tarih"]) - bas).days))
                yap = max(0, d["km"] - k["baslangic_km"])
                hak = k["km_limit"] * top / 365
                # Yeni sözleşmede kısa süreden sonuç çıkarılmaz; en az 30 gün gerekir.
                tah = yap / gec * top if gec >= 30 else None
                d["kira_km"] = {"yapilan": yap, "hak_bugun": round(k["km_limit"] * gec / 365), "hak_toplam": round(hak), "tahmin": round(tah) if tah is not None else None,
                                "asim": max(0, round(tah - hak)) if tah is not None else None,
                                "asim_tutar": round(max(0, tah - hak) * (k.get("asim_ucreti") or 0) * (1 + (k.get("kdv") or 0) / 100), 2) if tah is not None else None}
        d["lastik"] = ", ".join(sorted({r["mevsim"] for r in G["lastik"] if r["durum"] == "Takılı"})) or None
        out[i] = d
    return out


def yenilendi(k, hepsi):
    """Sözleşmenin ardından gelen yeni sözleşme girilmiş mi?"""
    return any(x["arac_id"] == k["arac_id"] and x["id"] != k["id"] and x["durum"] != "İptal" and x["baslangic"] > k["baslangic"] and x["bitis"] > k["bitis"] for x in hepsi)


def uyarilar(v, tur, ay, ert, bugun):
    b, U = bugun.isoformat(), []
    arac = {a["id"]: a for a in v["arac"]}
    sur = {s["id"]: s["ad"] for s in v["surucu"]}
    fir = {f["id"]: f["unvan"] for f in v["tedarikci"]}

    def ekle(tip, anahtar, tarih, baslik, detay="", arac_id=None, tablo=None, kid=None, tutar=None, onem=None):
        gun = gun_fark(tarih, bugun) if tarih else None
        if onem is None:
            onem = "kritik" if gun is not None and gun < 0 else "ciddi" if gun is not None and gun <= 7 else "uyari"
        anahtar = f"{anahtar}|{tarih or ''}"
        e = ert.get(anahtar)
        U.append(dict(tip=tip, anahtar=anahtar, tarih=tarih, gun=gun, onem=onem, baslik=baslik, detay=detay, arac_id=arac_id, tablo=tablo, kayit_id=kid, tutar=tutar, ertelendi=e if e and e > b else None))
    # kış lastiği dönemi
    ag = b[5:]
    kb, kt = ay["kis_bas"], ay["kis_bit"]
    kis = (ag >= kb or ag <= kt) if kb > kt else kb <= ag <= kt
    for a in v["arac"]:
        if a["durum"] in AKTIF_DISI:
            continue
        i, d, p = a["id"], tur[a["id"]], a["plaka"]
        for ad, tip, ne, tablo in (("muayene", "Muayene", "Araç muayenesi", "muayene"), ("egzoz", "Muayene", "Egzoz emisyon", "muayene"), ("trafik", "Sigorta", "Zorunlu trafik sigortası", "police"), ("kasko", "Sigorta", "Kasko", "police")):
            t = d.get(ad)
            if t and gun_fark(t, bugun) <= ay["gun_muayene" if tip == "Muayene" else "gun_sigorta"]:
                ekle(tip, f"{ad}:{i}", t, f"{p} · {ne}", "Süresi doldu" if t < b else "Yenilenmesi gerekiyor", i, tablo)
        if d.get("bakim_tarih") and gun_fark(d["bakim_tarih"], bugun) <= ay["gun_bakim"]:
            ekle("Bakım", f"bakim:{i}", d["bakim_tarih"], f"{p} · Periyodik bakım", "Bakım tarihi", i, "bakim")
        elif d.get("bakim_km") and d.get("km") and d["bakim_km"] - d["km"] <= ay["km_bakim"]:
            kal = d["bakim_km"] - d["km"]
            ekle("Bakım", f"bakimkm:{i}:{d['bakim_km']}", None, f"{p} · Periyodik bakım", f"Bakım km'si {tam(-kal)} km geçti" if kal < 0 else f"Bakıma {tam(kal)} km kaldı", i, "bakim", onem="kritik" if kal < 0 else "uyari")
        if d.get("hgs") is not None and d["hgs"] < ay["hgs_alt"]:
            ekle("HGS", f"hgs:{i}:{'eksi' if d['hgs'] < 0 else 'az'}", None, f"{p} · HGS bakiyesi düşük", f"Bakiye {para(d['hgs'])}", i, "hgs", onem="kritik" if d["hgs"] < 0 else "uyari")
        if kis and a.get("tip") not in ("Otomobil", "SUV", "Motosiklet", "İş makinesi", None) and d.get("lastik") == "Yaz":
            ekle("Lastik", f"kis:{i}:{b[:4]}", None, f"{p} · Kış lastiği takılı değil", f"Ticari araçlarda zorunlu dönem {kb[3:]}.{kb[:2]} – {kt[3:]}.{kt[:2]}", i, "lastik", onem="ciddi")
        kk = d.get("kira_km")
        if kk and kk["asim"] and kk["asim"] > kk["hak_toplam"] * .05:
            ekle("Kira", f"asim:{i}:{b[:7]}", None, f"{p} · Kira km aşımı bekleniyor", f"Bu gidişle {tam(kk['asim'])} km aşım" + (f", yaklaşık {para(kk['asim_tutar'])}" if kk["asim_tutar"] else ""), i, "kira", d["kira_id"], onem="uyari")
        if a["sahiplik"] in ("Şirket malı", "Leasing"):
            for yil in (bugun.year, bugun.year + 1):
                for tk, son in (("1. taksit (Ocak)", date(yil, 1, 31)), ("2. taksit (Temmuz)", date(yil, 7, 31))):
                    r = next((r for r in v["vergi"] if r["arac_id"] == i and r["yil"] == yil and r["taksit"] == tk), None)
                    kal = (son - bugun).days
                    if r and r.get("odeme_tarihi"):
                        continue
                    if (r and kal <= ay["gun_mtv"]) or (not r and -30 <= kal <= ay["gun_mtv"] and (a.get("alim_tarihi") or "") <= son.isoformat()):
                        ekle("MTV", f"mtv:{i}:{tk[0]}", son.isoformat(), f"{p} · MTV {tk.split(' (')[0]}", "Ödenmedi" if r else "Ödeme kaydı yok", i, "vergi", r and r["id"], r and r["tutar"])
    for k in v["kira"]:
        a = arac.get(k["arac_id"])
        if k["durum"] == "Devam ediyor" and a and a["durum"] not in AKTIF_DISI and not yenilendi(k, v["kira"]) and gun_fark(k["bitis"], bugun) <= (k.get("bildirim_gun") or ay["gun_kira"]):
            ekle("Kira", f"kira:{k['id']}", k["bitis"], f"{a['plaka']} · Kira sözleşmesi bitiyor" if k["bitis"] >= b else f"{a['plaka']} · Kira sözleşmesi bitti", f"{k['no']} · {fir.get(k['tedarikci_id'], '')}", k["arac_id"], "kira", k["id"])
    kira = {k["id"]: k for k in v["kira"]}
    for o in v["kira_odeme"]:
        if not o.get("odeme_tarihi") and gun_fark(o["vade"], bugun) <= ay["gun_kira_odeme"] and o["kira_id"] in kira:
            a = arac.get(o["arac_id"], {})
            ekle("Kira ödemesi", f"kiraod:{o['id']}", o["vade"], f"{a.get('plaka', '')} · {ay_adi(o.get('donem'))} kirası", fir.get(kira[o["kira_id"]]["tedarikci_id"], ""), o["arac_id"], "kira_odeme", o["id"], round(o["tutar"] * (1 + (o.get("kdv") or 0) / 100), 2))
    for c in v["ceza"]:
        if c.get("odeme_tarihi"):
            if c.get("rucu") == "Sürücüden tahsil edilecek":
                ekle("Ceza", f"rucu:{c['id']}", None, f"{arac.get(c['arac_id'], {}).get('plaka', '')} · Ceza sürücüden tahsil edilecek", sur.get(c.get("surucu_id"), "Sürücü belirsiz"), c["arac_id"], "ceza", c["id"], c.get("odenen") or c["tutar"], "bilgi")
            continue
        p = arac.get(c["arac_id"], {}).get("plaka", "")
        son = (date.fromisoformat(c.get("teblig_tarihi") or c["tarih"]) + timedelta(days=ay["ceza_indirim_gun"])).isoformat()
        if gun_fark(son, bugun) <= max(ay["gun_ceza"], 0):
            ind = c["tutar"] * (1 - ay["ceza_indirim_oran"] / 100)
            ekle("Ceza", f"ceza:{c['id']}", son, f"{p} · {c.get('tur') or 'Trafik cezası'}", f"İndirimli ödeme {para(ind)}" if son >= b else "İndirim süresi geçti, ödenmedi", c["arac_id"], "ceza", c["id"], c["tutar"])
    for h in v["hgs"]:
        if h["tur"] == "İhlalli geçiş" and not h.get("odeme_tarihi"):
            son = (date.fromisoformat(h["tarih"]) + timedelta(days=ay["hgs_cezasiz_gun"])).isoformat()
            ekle("HGS", f"ihlal:{h['id']}", son, f"{arac.get(h['arac_id'], {}).get('plaka', '')} · HGS ihlalli geçiş", (h.get("yer") or "") + (" · cezasız ödeme için son gün" if son >= b else " · cezasız ödeme süresi geçti"), h["arac_id"], "hgs", h["id"], h["tutar"])
    for s in v["surucu"]:
        if s.get("durum") == "Ayrıldı":
            for i, d in tur.items():
                if d.get("surucu_id") == s["id"]:
                    ekle("Sürücü", f"ayrildi:{s['id']}:{i}", None, f"{s['ad']} ayrıldı, araç üzerinde", arac[i]["plaka"] + " zimmeti kapatılmalı", i, "zimmet", d["zimmet_id"], onem="kritik")
            continue
        for ad, ne in (("ehliyet_bitis", "Ehliyet"), ("src_bitis", "SRC belgesi"), ("psiko_bitis", "Psikoteknik")):
            if s.get(ad) and gun_fark(s[ad], bugun) <= ay["gun_belge"]:
                ekle("Sürücü", f"{ad}:{s['id']}", s[ad], f"{s['ad']} · {ne}", "Süresi doldu" if s[ad] < b else "Süresi doluyor", None, "surucu", s["id"])
    talep = {t["id"]: t for t in v["talep"]}
    for k in v["teklif"]:
        t = talep.get(k["talep_id"])
        if t and t["durum"] in ("Yeni", "Teklif toplanıyor", "Onayda") and k.get("gecerlilik") and 0 <= gun_fark(k["gecerlilik"], bugun) <= ay["gun_teklif"]:
            ekle("Satınalma", f"teklif:{k['id']}", k["gecerlilik"], f"{t['no']} · Teklif geçerliliği doluyor", fir.get(k["tedarikci_id"], ""), None, "teklif", k["id"])
    for t in v["talep"]:
        if t["durum"] not in ("Teslim alındı", "Reddedildi") and t.get("ihtiyac_tarihi") and gun_fark(t["ihtiyac_tarihi"], bugun) <= 14:
            ekle("Satınalma", f"talep:{t['id']}", t["ihtiyac_tarihi"], f"{t['no']} · {t['baslik']}", f"İhtiyaç tarihi · {t['durum']}", None, "talep", t["id"])
    for g in v["gorev"]:
        if not g.get("tamam") and g.get("tarih") and gun_fark(g["tarih"], bugun) <= ay["gun_gorev"]:
            ekle("Yapılacak", f"gorev:{g['id']}", g["tarih"], g["baslik"], arac.get(g.get("arac_id"), {}).get("plaka", ""), g.get("arac_id"), "gorev", g["id"])
    sira = {"kritik": 0, "ciddi": 1, "uyari": 2, "bilgi": 3}
    U.sort(key=lambda u: (sira[u["onem"]], u["gun"] if u["gun"] is not None else 0, u["baslik"]))
    return U


# ------------------------------------------------------------------ Excel
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
SINIR = 60000


def _sutun(ref):
    n = 0
    for c in ref:
        if c.isalpha():
            n = n * 26 + ord(c.upper()) - 64
    return n - 1


def _xml(z, ad):
    if z.getinfo(ad).file_size > 300_000_000:
        raise Hata("Excel dosyası çok büyük")
    veri = z.read(ad)
    if b"<!DOCTYPE" in veri[:2000]:
        raise Hata("Excel dosyası okunamadı")
    return ET.fromstring(veri)


def xlsx_oku(veri):
    try:
        z = zipfile.ZipFile(io.BytesIO(veri))
        ortak = []
        if "xl/sharedStrings.xml" in z.namelist():
            ortak = ["".join(t.text or "" for t in si.iter(NS + "t") if t is not None) for si in _xml(z, "xl/sharedStrings.xml").findall(NS + "si")]
        tarihli = set()
        if "xl/styles.xml" in z.namelist():
            s = _xml(z, "xl/styles.xml")
            ozel = {int(n.get("numFmtId")): n.get("formatCode", "") for n in s.iter(NS + "numFmt")}
            xfs = s.find(NS + "cellXfs")
            for i, x in enumerate(xfs if xfs is not None else []):
                f = int(x.get("numFmtId", 0))
                kod = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", ozel.get(f, "")).lower()
                if f in range(14, 23) or f in (45, 46, 47) or re.search(r"[dgy]|h+:|mm:s", kod.replace("general", "")):
                    tarihli.add(i)
        wb = _xml(z, "xl/workbook.xml")
        ilis = {r.get("Id"): r.get("Target") for r in _xml(z, "xl/_rels/workbook.xml.rels")}
        out = []
        for sh in wb.find(NS + "sheets"):
            hedef = ilis[sh.get(RNS + "id")].lstrip("/")
            hedef = hedef if hedef.startswith("xl/") else "xl/" + hedef
            if hedef not in z.namelist():
                continue
            sat = []
            for r in _xml(z, hedef).iter(NS + "row"):
                rn = int(r.get("r") or len(sat) + 1)
                if rn > SINIR:
                    break
                while len(sat) < rn - 1:
                    sat.append([])
                hs = []
                for c in r.findall(NS + "c"):
                    i = _sutun(c.get("r")) if c.get("r") else len(hs)
                    if i > 200:
                        continue
                    while len(hs) < i:
                        hs.append("")
                    t, vv = c.get("t"), c.find(NS + "v")
                    if t == "inlineStr":
                        x = "".join(q.text or "" for q in c.iter(NS + "t"))
                    elif vv is None or vv.text is None:
                        x = ""
                    elif t == "s":
                        x = ortak[int(vv.text)]
                    elif t in ("str", "e", "d"):
                        x = vv.text
                    elif t == "b":
                        x = "Evet" if vv.text == "1" else "Hayır"
                    else:
                        x = float(vv.text)
                        if int(c.get("s") or 0) in tarihli:
                            d = datetime(1899, 12, 30) + timedelta(days=x)
                            d = (d + timedelta(milliseconds=500)).replace(microsecond=0)
                            x = d.strftime("%H:%M") if d.year < 1901 else d.strftime("%Y-%m-%d %H:%M:%S" if d.time() != datetime.min.time() else "%Y-%m-%d")
                        elif x == int(x):
                            x = int(x)
                    hs.append(x)
                sat.append(hs)
            out.append({"ad": sh.get("name"), "satirlar": sat})
        return out
    except Hata:
        raise
    except Exception:
        raise Hata("Excel dosyası okunamadı. Dosyayı Excel'de açıp .xlsx olarak yeniden kaydedin.")


class _Tablo(HTMLParser):
    def __init__(self):
        super().__init__()
        self.s, self.h = [], None

    def handle_starttag(self, t, _):
        if t == "tr":
            self.s.append([])
        elif t in ("td", "th"):
            self.h = ""

    def handle_data(self, d):
        if self.h is not None:
            self.h += d

    def handle_endtag(self, t):
        if t in ("td", "th") and self.h is not None:
            if not self.s:
                self.s.append([])
            self.s[-1].append(" ".join(self.h.split()))
            self.h = None


def tablo_oku(veri):
    """xlsx, csv ya da (banka çıktılarında sık görülen) HTML biçimli .xls okur."""
    if veri[:2] == b"PK":
        return xlsx_oku(veri)
    if veri[:4] == b"\xd0\xcf\x11\xe0":
        raise Hata("Bu eski biçim bir .xls dosyası. Excel'de açıp “Farklı Kaydet → Excel Çalışma Kitabı (.xlsx)” ile kaydedin.")
    for kod in ("utf-16",) if veri[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1254"):
        try:
            m = veri.decode(kod)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise Hata("Dosyanın karakter kodlaması anlaşılamadı")
    if re.search(r"<(table|html)", m[:5000], re.I):
        p = _Tablo()
        p.feed(m)
        return [{"ad": "Tablo", "satirlar": p.s[:SINIR]}]
    ilk = m[:4000]
    ayr = max(";\t,", key=ilk.count)
    return [{"ad": "CSV", "satirlar": [r for _, r in zip(range(SINIR), csv.reader(io.StringIO(m), delimiter=ayr))]}]


def _harf(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def xlsx_yaz(sayfalar):
    """sayfalar: [{ad, baslik?, sutunlar:[{ad,tip}], satirlar:[[...]], toplam?:[...]}]"""
    def kacis(s):
        return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", str(s)))

    def hucre(ref, v, tip, kalin=0):
        """v düz değer ya da {v, tip, kalin, git: sayfa sırası, f: formül} olabilir."""
        if isinstance(v, dict):
            tip, kalin = v.get("tip", tip), v.get("kalin", kalin)
            if v.get("git"):
                bag.append((ref, v["git"]))
                return f'<c r="{ref}" s="9" t="inlineStr"><is><t>{kacis(v["v"])}</t></is></c>'
            if v.get("f"):
                return f'<c r="{ref}" s="{7 if tip in ("para", "sayi") else 8}"><f>{kacis(v["f"])}</f><v>{v["v"]}</v></c>'
            v = v.get("v")
        if v is None or v == "":
            return f'<c r="{ref}" s="{8 if kalin else 0}"/>' if kalin else ""
        if tip == "tarih" and isinstance(v, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", v):
            return f'<c r="{ref}" s="3"><v>{(date.fromisoformat(v) - date(1899, 12, 30)).days}</v></c>'
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            s = {"para": 4, "sayi": 4, "tam": 5}.get(tip, 0)
            return f'<c r="{ref}" s="{s + 3 if kalin and s else 8 if kalin else s}"><v>{v}</v></c>'
        return f'<c r="{ref}" s="{8 if kalin else 0}" t="inlineStr"><is><t xml:space="preserve">{kacis(v)}</t></is></c>'

    def uzun(v, tip):
        """Hücrenin Excel'de görünen uzunluğu; dar sütunda sayı yerine #### çıkmasın."""
        if isinstance(v, dict):
            v, tip = v.get("v"), v.get("tip", tip)
        if isinstance(v, (int, float)) and tip in ("para", "sayi", "tam"):
            return len(f"{v:,.0f}" if tip == "tam" else f"{v:,.2f}") + 1
        return len(str(v))
    b = io.BytesIO()
    adlar = []
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for n, s in enumerate(sayfalar, 1):  # adlar önce belirlenir, bağlantılar bunlara gider
            ad = re.sub(r"[\\/*?:\[\]]", " ", s["ad"])[:28].strip("' ") or f"Sayfa{n}"
            while ad.lower() in [x.lower() for x in adlar]:
                ad = ad[:26] + f" {n}"
            adlar.append(ad)
        for n, s in enumerate(sayfalar, 1):
            st, sat, x, r, bag = s["sutunlar"], s["satirlar"], [], 1, []
            if s.get("baslik"):
                x.append(f'<row r="1" ht="22" customHeight="1"><c r="A1" s="2" t="inlineStr"><is><t>{kacis(s["baslik"])}</t></is></c></row>')
                r = 3
            bas = r
            x.append(f'<row r="{r}">' + "".join(f'<c r="{_harf(i)}{r}" s="1" t="inlineStr"><is><t>{kacis(c["ad"])}</t></is></c>' for i, c in enumerate(st)) + "</row>")
            for h in sat:
                r += 1
                x.append(f'<row r="{r}">' + "".join(hucre(f"{_harf(i)}{r}", v, st[i].get("tip")) for i, v in enumerate(h[:len(st)])) + "</row>")
            son = r
            if s.get("alt_toplam") and sat:  # Excel'de süzülünce yalnız görünen satırları toplar
                s["toplam"] = [None if i not in s["alt_toplam"] else {"f": f"SUBTOTAL(109,{_harf(i)}{bas + 1}:{_harf(i)}{son})", "tip": st[i].get("tip"),
                               "v": round(sum(h[i] for h in sat if isinstance(h[i], (int, float))), 2)} for i in range(len(st))]
                if s["toplam"][0] is None:
                    s["toplam"][0] = "Toplam"
            if s.get("toplam"):
                r += 1
                x.append(f'<row r="{r}">' + "".join(hucre(f"{_harf(i)}{r}", v, st[i].get("tip"), 1) for i, v in enumerate(s["toplam"][:len(st)])) + "</row>")
            gen = "".join(f'<col min="{i + 1}" max="{i + 1}" width="{min(48, max([len(c["ad"])] + [uzun(h[i], c.get("tip")) for h in sat[:300] + ([s["toplam"]] if s.get("toplam") else []) if i < len(h) and h[i] is not None]) + 4)}" customWidth="1"/>' for i, c in enumerate(st))
            z.writestr(f"xl/worksheets/sheet{n}.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetPr><pageSetUpPr fitToPage="1"/></sheetPr><sheetViews><sheetView showGridLines="0" workbookViewId="0">'
                       f'<pane ySplit="{bas}" topLeftCell="A{bas + 1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols>{gen}</cols><sheetData>{"".join(x)}</sheetData>' + ("" if s.get("suzgecsiz") else f'<autoFilter ref="A{bas}:{_harf(len(st) - 1)}{son}"/>')
                       + ("<hyperlinks>" + "".join(f'<hyperlink ref="{h}" location="{escape(chr(39) + adlar[g - 1].replace(chr(39), chr(39) * 2) + chr(39) + "!A1", {chr(34): "&quot;"})}"/>' for h, g in bag) + "</hyperlinks>" if bag else "")
                       + '<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/><pageSetup paperSize="9" orientation="landscape" fitToHeight="0"/></worksheet>')
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{n}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' for n in range(1, len(adlar) + 1)) + "</Types>")
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{escape(a, {chr(34): "&quot;"})}" sheetId="{n}" r:id="rId{n}"/>' for n, a in enumerate(adlar, 1)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{n}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{n}.xml"/>' for n in range(1, len(adlar) + 1))
                   + f'<Relationship Id="rId{len(adlar) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
        xf = lambda f, font=0, fill=0, ek="": f'<xf numFmtId="{f}" fontId="{font}" fillId="{fill}" borderId="0" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1"{ek}'
        z.writestr("xl/styles.xml", '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="1"><numFmt numFmtId="164" formatCode="dd\\.mm\\.yyyy"/></numFmts>'
                   '<fonts count="5"><font><sz val="10"/><name val="Segoe UI"/></font><font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Segoe UI"/></font><font><b/><sz val="14"/><color rgb="FF1E3A6E"/><name val="Segoe UI"/></font><font><b/><sz val="10"/><name val="Segoe UI"/></font><font><u/><sz val="10"/><color rgb="FF1D5FD1"/><name val="Segoe UI"/></font></fonts>'
                   '<fills count="4"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF1E3A6E"/></patternFill></fill><fill><patternFill patternType="solid"><fgColor rgb="FFE8EEF8"/></patternFill></fill></fills>'
                   '<borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="10">'
                   + xf(0) + "/>" + xf(0, 1, 2) + "/>" + xf(0, 2) + "/>" + xf(164) + "/>" + xf(4) + "/>" + xf(3) + "/>" + xf(0, 3, 3) + "/>" + xf(4, 3, 3) + "/>" + xf(3, 3, 3) + "/>" + xf(0, 4) + "/></cellXfs></styleSheet>")
    return b.getvalue()
