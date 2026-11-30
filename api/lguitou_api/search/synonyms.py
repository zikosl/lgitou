"""Starting synonym groups: Arabic, French and Algerian Darija words for a thing.

A STARTING SET written without any search log and not yet reviewed by a person.
docs/search.md asks for about 300 groups reviewed by hand, grown from the
searches that found nothing. Loaded by db/seed.py. Add new groups at the end:
the position of a group is its number.
"""

from lguitou_api.search.normalize import normalize

GROUPS: tuple[tuple[str, ...], ...] = (
    ("حقيبة", "شنطة", "صاك", "sac", "sacoche", "chanta"),
    ("حذاء رياضي", "سبرديلة", "سبادري", "basket", "sneakers", "sbardila", "espadrille"),
    ("شاحن", "شارجور", "chargeur", "charger"),
    ("خلاط", "ميكسور", "mixeur", "mixer", "blender"),
    ("صوفية", "تريكو", "pull", "tricot"),
    ("سماعات", "كيتمان", "ecouteurs", "kitman", "earphones"),
    ("ساعة", "مقانة", "مڨانة", "montre", "magana"),
    ("نظارات", "نواظر", "lunettes"),
    ("سروال", "pantalon", "sarwal"),
    ("قميص", "شوميز", "chemise"),
    ("فستان", "روبة", "robe"),
    ("جاكيت", "فيستا", "veste", "blouson", "jacket"),
    ("محفظة", "بورتفوي", "portefeuille", "wallet"),
    ("مقلاة", "poele"),
    ("طنجرة", "marmite"),
    ("كاسرونة", "casserole"),
    ("كوكوت", "cocotte"),
    ("كاس", "كيسان", "verre"),
    ("فنجان", "tasse"),
    ("عطر", "ريحة", "parfum"),
    ("كريم", "creme"),
    ("مكياج", "ماكياج", "maquillage"),
    ("سيشوار", "مجفف شعر", "seche cheveux", "sechoir"),
    ("مكواة", "fer a repasser"),
    ("مصباح", "لمبة", "lampe", "lamba"),
    ("انتيشوك", "غطاء هاتف", "كوك", "coque", "antichoc"),
    ("كابل", "كابلو", "cable"),
    ("باور بانك", "power bank", "powerbank", "batterie externe"),
    ("مكنسة", "اسبيراتور", "aspirateur"),
    ("لعبة", "jouet"),
    ("تقاشر", "جوارب", "chaussettes"),
    ("صندل", "sandale"),
    ("كلاكيط", "claquette", "tong"),
    ("حزام", "سنتورة", "ceinture"),
    ("كاسكيطة", "قبعة", "casquette"),
    ("كوفرلي", "غطاء سرير", "couvre lit"),
    ("ماتلا", "فراش", "matelas"),
    ("زربية", "tapis"),
    ("ريدو", "ستارة", "rideau"),
    ("ميزان", "balance"),
    ("موس", "سكين", "couteau"),
    ("مغرفة", "ملعقة", "cuillere"),
    ("شيتة", "فرشاة", "brosse"),
    ("كاميرا", "camera"),
    ("ميكرو", "micro"),
    ("كرسي", "chaise"),
    ("طاولة", "طابلة", "table"),
    ("حفاظات", "ليكوش", "couches"),
    ("بيجامة", "pyjama"),
    ("تيشورت", "t shirt", "tee shirt", "tshirt"),
    ("سورفيت", "survetement"),
)

ROWS = tuple(
    {"group_no": number, "term": term, "term_norm": normalize(term)}
    for number, group in enumerate(GROUPS, start=1)
    for term in group
)
