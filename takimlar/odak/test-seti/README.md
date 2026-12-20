# test-seti/

Jüri Heyeti'nin modeli test edeceği veri. Görev türü **anahtar nokta tahmini** (hedef noktası: kafanın ön üstü, alnın üst ortası) olduğundan, [Test Seti Biçimleri](https://docs.t3gemstone.org/tr/competitions/t3-gemstone-challenge/edge-ai/test-set-formats)'ndeki nesne tespiti biçimine her kafa için bir nokta eklenmiştir:

```
test-seti/
├── siniflar.txt          "kafa"
├── goruntuler/ornek_001.jpg ...
└── etiketler/ornek_001.txt ...
```

Etiket dosyasında her kafa bir satırdır; tüm değerler görüntü genişliği/yüksekliğine bölünmüştür (0..1), ondalık ayırıcı noktadır:

```
<sınıf> <kutu_merkez_x> <kutu_merkez_y> <kutu_genişlik> <kutu_yükseklik> <hedef_x> <hedef_y>
0 0.512 0.430 0.320 0.450 0.530 0.215
```

- Kutu, kafanın tamamını içine alır: kafatasının üstünden çeneye, kulaktan kulağa. Kabarık ya da dik saç kutuya katılmaz (saç biçimi metriği etkilemesin diye); kutunun yüksekliği metrikte ölçek olarak kullanılır.
- Hedef noktası, alnın üst ortasıdır: yüzün orta çizgisinde, saç çizgisinin hemen altı (şapkalı kişilerde şapkanın alt kenarının hemen altı).
- Kafa içermeyen görüntünün etiket dosyası boştur.

**Kaynak:** SFHQ-T2I veri setindeki yapay zekâ ile üretilmiş yüzler (MIT lisansı, https://github.com/SelfishGene/SFHQ-T2I-dataset). Görüntüler gerçek kişilere ait değildir; bu nedenle kişisel veri içermez (şartname md. 8). 80 görüntü: Kaggle'da sabit tohumla (42) rastgele seçilen 150 görüntü sırayla açıldı, kafanın üstü kadraj dışında kalanlar atlandı ve ilk 80 uygun görüntü `training/test_seti_etiketle.py` ile elle etiketlendi. Kullanılan modeller bu görüntülerle eğitilmedi ve takım ince ayar yapmadı.
