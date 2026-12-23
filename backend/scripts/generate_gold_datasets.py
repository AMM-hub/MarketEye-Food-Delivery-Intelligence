"""Reproducible generator building all 5 synthetic regression suites from scratch (500/300/400/100/100 = 1,400 records).

All platform, restaurant, bank, cloud-kitchen, and regulatory names are 100% fictional showcase fixtures.
Scores produced by these datasets are regression scores on author-generated data, not real-world market accuracy.
"""

import json
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parent.parent / "gold_datasets"


def build_entity_pairs_500() -> list[dict]:
    """Generate 500 diverse bilingual fictional restaurant entity resolution pairs."""
    pairs: list[dict] = [
        {
            "id": "EP-001",
            "expected_match": True,
            "left": {"name_en": "Harbor Burger", "name_ar": "هاربور برغر", "latitude": 26.2335, "longitude": 50.5378, "block_no": 428},
            "right": {"name_en": "Harbor Burger Seef", "name_ar": "هاربور برجر السيف", "latitude": 26.2339, "longitude": 50.5380, "block_no": 428},
        },
        {
            "id": "EP-002",
            "expected_match": True,
            "left": {"name_en": "Crescent Grill Restaurant", "name_ar": "مطعم مشويات الهلال", "latitude": 26.1306, "longitude": 50.5733, "block_no": 905},
            "right": {"name_en": "Crescent Grill", "name_ar": "مشويات الهلال", "latitude": 26.1308, "longitude": 50.5730, "block_no": 905},
        },
        {
            "id": "EP-003",
            "expected_match": True,
            "left": {"name_en": "RoastHouse Coffee BH", "name_ar": "روست هاوس كافيه", "latitude": 26.2165, "longitude": 50.5831, "block_no": 338},
            "right": {"name_en": "RoastHouse Coffee", "name_ar": "روست هاوس كوفي", "latitude": 26.2166, "longitude": 50.5833, "block_no": 338},
        },
        {
            "id": "EP-004",
            "expected_match": True,
            "left": {"name_en": "Saffron Courtyard Cafe", "name_ar": "ساحة الزعفران كافيه", "latitude": 26.2335, "longitude": 50.5378, "block_no": 428},
            "right": {"name_en": "Saffron Courtyard", "name_ar": "ساحة الزعفران", "latitude": 26.2336, "longitude": 50.5379, "block_no": 428},
        },
        {
            "id": "EP-005",
            "expected_match": True,
            "left": {"name_en": "Forno Bay Pizza", "name_ar": "فورنو باي بيتزا", "latitude": 26.2138, "longitude": 50.6063, "block_no": 340},
            "right": {"name_en": "Forno Bay Juffair", "name_ar": "فورنو باي الجفير", "latitude": 26.2140, "longitude": 50.6061, "block_no": 340},
        },
        {
            "id": "EP-006",
            "expected_match": False,
            "note": "Shared CloudFork hub coordinates MUST NOT merge distinct brands",
            "left": {"name_en": "Cedar Wraps", "name_ar": "لفائف الارز", "latitude": 26.1910, "longitude": 50.5200, "block_no": 457, "phone": "+97300001111"},
            "right": {"name_en": "GrillCloud", "name_ar": "جريل كلاود", "latitude": 26.1910, "longitude": 50.5200, "block_no": 457, "phone": "+97300001111"},
        },
        {
            "id": "EP-007",
            "expected_match": False,
            "note": "Distinct mall neighbors sharing Seef Block 428",
            "left": {"name_en": "Seaside Smash", "name_ar": "سيسايد سماش", "latitude": 26.2335, "longitude": 50.5378, "block_no": 428},
            "right": {"name_en": "FlamePatty Burgers", "name_ar": "فليم باتي", "latitude": 26.2335, "longitude": 50.5378, "block_no": 428},
        },
    ]

    positive_brands = [
        ("Harbor Burger", "هاربور برجر"),
        ("Crescent Grill", "مشويات الهلال"),
        ("Saffron Courtyard", "ساحة الزعفران"),
        ("Manama Spice Cafe", "مقهى بهارات المنامة"),
        ("Forno Bay", "فورنو باي"),
        ("Cocoa Bay Patisserie", "كوكو باي"),
        ("Crispy Cove Chicken", "كريسبي كوف"),
        ("RoastHouse Coffee", "روست هاوس كوفي"),
        ("Seaside Smash", "سيسايد سماش"),
        ("Golden Crisp", "جولدن كريسپ"),
        ("FlamePatty Burgers", "فليم باتي"),
        ("Cedar Wraps", "لفائف الارز"),
        ("GrillCloud", "جريل كلاود"),
        ("Amber Hearth", "أمبر هيرث"),
        ("Coral Oven", "كورال أوفن"),
        ("Dune Roast", "ديون روست"),
        ("Marina Bistro", "مارينا بيسترو"),
        ("Oasis Table", "أواسيس تيبل"),
        ("Pearl Kettle", "بيرل كيتل"),
        ("Breeze Bakery", "بريز بيكري"),
        ("Palm Skillet", "بالم سكيليت"),
        ("Bay Noodles", "باي نودلز"),
        ("Lantern Tea", "لانترن تي"),
        ("Harbor Tacos", "هاربور تاكوز"),
        ("Sandstone Grill", "ساندستون جريل"),
        ("Silver Fork Demo", "سيلفر فورك"),
        ("Tide Sushi Demo", "تايد سوشي"),
        ("Coastal Bowls", "كوستال بولز"),
    ]
    areas = [
        ("Seef", "السيف", 26.2335, 50.5378, 428),
        ("Juffair", "الجفير", 26.2138, 50.6063, 340),
        ("Adliya", "العدلية", 26.2165, 50.5831, 338),
        ("Riffa", "الرفاع", 26.1306, 50.5733, 905),
        ("Muharraq", "المحرق", 26.2660, 50.6190, 240),
        ("Saar", "سار", 26.1912, 50.4832, 525),
        ("Isa Town", "مدينة عيسى", 26.1736, 50.5478, 801),
        ("Manama", "المنامة", 26.2361, 50.5756, 317),
        ("Amwaj", "أمواج", 26.2845, 50.6625, 257),
        ("Hamad Town", "مدينة حمد", 26.1156, 50.5069, 1204),
    ]

    idx = len(pairs) + 1
    for en, ar in positive_brands:
        for area_en, area_ar, lat, lon, blk in areas[:9]:
            if len(pairs) >= 250:
                break
            pairs.append({
                "id": f"EP-{idx:03d}",
                "expected_match": True,
                "left": {"name_en": f"{en} {area_en}", "name_ar": f"{ar} {area_ar}", "latitude": lat, "longitude": lon, "block_no": blk},
                "right": {"name_en": en, "name_ar": ar, "latitude": round(lat + 0.0001, 4), "longitude": round(lon + 0.0001, 4), "block_no": blk},
            })
            idx += 1

    # (A) Distinct branches far apart
    for en, ar in positive_brands:
        for a_idx in range(len(areas) - 1):
            if len(pairs) >= 350:
                break
            a1 = areas[a_idx]
            a2 = areas[(a_idx + 3) % len(areas)]
            if a1[4] == a2[4]:
                continue
            pairs.append({
                "id": f"EP-{idx:03d}",
                "expected_match": False,
                "note": f"Distinct branches ({a1[0]} vs {a2[0]})",
                "left": {"name_en": f"{en} {a1[0]}", "name_ar": f"{ar} {a1[1]}", "latitude": a1[2], "longitude": a1[3], "block_no": a1[4]},
                "right": {"name_en": f"{en} {a2[0]}", "name_ar": f"{ar} {a2[1]}", "latitude": a2[2], "longitude": a2[3], "block_no": a2[4]},
            })
            idx += 1

    # (B) CloudFork shared-hub same-coordinate & phone traps
    ck_brands = [
        ("Cedar Wraps", "لفائف الارز"), ("GrillCloud", "جريل كلاود"), ("BiteBox Hub", "بايت بوكس"),
        ("GreenBowl Lab", "جرين بول"), ("Falafel Craft", "فلافل كرافت"), ("PitaCloud", "بيتا كلاود"),
        ("NoodleDock", "نودل دوك"), ("WrapStation", "راب ستيشن"), ("CrustLab", "كرست لاب"),
        ("SweetDrop", "سويت دروب"), ("MatchaDock", "ماتشا دوك"), ("HealthFork", "هيلث فورك"),
    ]
    hubs = [
        (26.1910, 50.5200, 457, "+97300001111"),
        (26.2165, 50.5831, 338, "+97300002222"),
        (26.1156, 50.5069, 1204, "+97300003333"),
    ]
    for i in range(len(ck_brands)):
        for j in range(i + 1, len(ck_brands)):
            if len(pairs) >= 440:
                break
            lat, lon, blk, ph = hubs[(i + j) % len(hubs)]
            b1, b2 = ck_brands[i], ck_brands[j]
            pairs.append({
                "id": f"EP-{idx:03d}",
                "expected_match": False,
                "note": "Shared CloudFork dark kitchen coords & phone trap",
                "left": {"name_en": b1[0], "name_ar": b1[1], "latitude": lat, "longitude": lon, "block_no": blk, "phone": ph},
                "right": {"name_en": b2[0], "name_ar": b2[1], "latitude": lat, "longitude": lon, "block_no": blk, "phone": ph},
            })
            idx += 1

    # (C) Stopword single-token & generic cuisine traps up to 500
    prefixes = [
        ("Gulf", "الخليج"), ("Turkish", "التركي"), ("Indian", "الهندي"), ("Syrian", "الشامي"),
        ("Italian", "الإيطالي"), ("Royal", "الملكي"), ("Golden", "الذهبي"), ("Palm", "النخيل"),
    ]
    nouns = [("Grill", "مشويات"), ("Bakery", "مخبز"), ("Kitchen", "مطبخ"), ("Sweets", "حلويات")]
    pi = 0
    while len(pairs) < 500:
        p1 = prefixes[pi % len(prefixes)]
        p2 = prefixes[(pi + 3) % len(prefixes)]
        nn = nouns[(pi // len(prefixes)) % len(nouns)]
        area = areas[pi % len(areas)]
        pairs.append({
            "id": f"EP-{idx:03d}",
            "expected_match": False,
            "note": "Stopword/generic descriptor conflict guard",
            "left": {"name_en": f"{p1[0]} {nn[0]}", "name_ar": f"{nn[1]} {p1[1]}", "latitude": area[2], "longitude": area[3], "block_no": area[4]},
            "right": {"name_en": f"{p2[0]} {nn[0]}", "name_ar": f"{nn[1]} {p2[1]}", "latitude": area[2], "longitude": area[3], "block_no": area[4]},
        })
        idx += 1
        pi += 1

    return pairs[:500]


def build_product_matches_300() -> list[dict]:
    """Generate 300 bilingual menu item product matching pairs from scratch."""
    pairs: list[dict] = [
        {"id": "PM-001", "expected_match": True, "left": {"name": "Double Beef Burger", "category": "Burgers"}, "right": {"name": "Double Beef Burger", "category": "Burgers"}},
        {"id": "PM-002", "expected_match": True, "left": {"name": "Iced Latte Medium", "category": "Coffee"}, "right": {"name": "آيس لاتيه وسط", "category": "Coffee"}},
        {"id": "PM-003", "expected_match": True, "left": {"name": "Classic Cheese Burger", "category": "Burgers"}, "right": {"name": "Classic Cheeseburger", "category": "Burgers"}},
        {"id": "PM-004", "expected_match": False, "note": "Double Beef vs Double Cheese trap", "left": {"name": "Double Beef Burger", "category": "Burgers"}, "right": {"name": "Double Cheese Burger", "category": "Burgers"}},
        {"id": "PM-005", "expected_match": False, "note": "Single item vs Meal combo trap", "left": {"name": "Double Beef Burger", "category": "Burgers"}, "right": {"name": "Double Burger Meal", "category": "Burgers"}},
        {"id": "PM-006", "expected_match": False, "left": {"name": "Iced Latte Medium", "category": "Coffee"}, "right": {"name": "Iced Latte Large", "category": "Coffee"}},
        {"id": "PM-007", "expected_match": False, "left": {"name": "Crispy Chicken Burger", "category": "Burgers"}, "right": {"name": "Grilled Beef Burger", "category": "Burgers"}},
        {"id": "PM-008", "expected_match": True, "left": {"name": "Iced Latte Large", "category": "Coffee"}, "right": {"name": "آيس لاتيه كبير", "category": "Coffee"}},
        {"id": "PM-009", "expected_match": True, "left": {"name": "Double Beef Burger Meal", "category": "Burgers"}, "right": {"name": "وجبة دبل برجر لحم", "category": "Burgers"}},
        {"id": "PM-010", "expected_match": True, "left": {"name": "Chicken Burger Small", "category": "Burgers"}, "right": {"name": "برجر دجاج صغير", "category": "Burgers"}},
    ]
    idx = len(pairs) + 1

    true_templates = [
        ("Double Beef Burger", "دبل برجر لحم", "Burgers"),
        ("Double Cheese Burger", "دبل برجر جبن", "Burgers"),
        ("Single Beef Burger", "سنجل برجر لحم", "Burgers"),
        ("Single Cheese Burger", "سنجل برجر جبن", "Burgers"),
        ("Chicken Burger", "برجر دجاج", "Burgers"),
        ("Chicken Burger Small", "برجر دجاج صغير", "Burgers"),
        ("Chicken Burger Medium", "برجر دجاج وسط", "Burgers"),
        ("Chicken Burger Large", "برجر دجاج كبير", "Burgers"),
        ("Iced Latte Small", "آيس لاتيه صغير", "Coffee"),
        ("Iced Latte Medium", "آيس لاتيه وسط", "Coffee"),
        ("Iced Latte Large", "آيس لاتيه كبير", "Coffee"),
        ("Double Beef Burger Meal", "وجبة دبل برجر لحم", "Burgers"),
        ("Single Cheese Burger Meal", "وجبة سنجل تشيز برجر", "Burgers"),
        ("Beef Pizza Large", "بيتزا لحم كبير", "Pizza"),
        ("Chicken Shawarma Small", "شاورما دجاج صغير", "Arabic Cuisine"),
    ]
    ar_variants = [
        lambda s: s,
        lambda s: s.replace("آ", "أ"),
        lambda s: s.replace("ة", "ه"),
        lambda s: f"{s} ",
        lambda s: s.replace("تشيز", "جيز"),
        lambda s: s.replace("برجر", "برغر"),
        lambda s: s.replace("كوفي", "كافيه"),
        lambda s: s.replace("شاورما", "شاورمه"),
        lambda s: s.replace("صغير", "صغيره"),
        lambda s: s.replace("كبير", "كبيره"),
    ]
    for en, ar, cat in true_templates:
        for fn in ar_variants:
            if len(pairs) >= 150:
                break
            pairs.append({
                "id": f"PM-{idx:03d}",
                "expected_match": True,
                "left": {"name": en, "category": cat},
                "right": {"name": fn(ar), "category": cat},
            })
            idx += 1

    traps = [
        ("Double Beef Burger", "Double Cheese Burger", "Burgers", "Burgers"),
        ("Double Beef Burger", "Double Beef Burger Meal", "Burgers", "Burgers"),
        ("Single Cheese Burger", "Double Cheese Burger", "Burgers", "Burgers"),
        ("Chicken Burger Small", "Chicken Burger Large", "Burgers", "Burgers"),
        ("Iced Latte Small", "Iced Latte Medium", "Coffee", "Coffee"),
        ("Iced Latte Medium", "Iced Latte Large", "Coffee", "Coffee"),
        ("Chicken Shawarma", "Beef Shawarma", "Arabic Cuisine", "Arabic Cuisine"),
        ("Beef Burger Meal", "Chicken Burger Meal", "Burgers", "Burgers"),
        ("Single Beef Burger", "Single Cheese Burger", "Burgers", "Burgers"),
        ("Hot Coffee Small", "Iced Coffee Small", "Coffee", "Coffee"),
        ("Double Chicken Burger", "Double Beef Burger", "Burgers", "Burgers"),
        ("Pizza Large", "Pizza Medium", "Pizza", "Pizza"),
        ("Iced Latte", "Iced Latte", "Coffee", "Desserts"),
        ("Cheese Pizza Meal", "Cheese Pizza", "Pizza", "Pizza"),
        ("Veggie Burger", "Beef Burger", "Burgers", "Burgers"),
    ]
    k = 0
    while len(pairs) < 300:
        l_n, r_n, l_c, r_c = traps[k % len(traps)]
        pairs.append({
            "id": f"PM-{idx:03d}",
            "expected_match": False,
            "left": {"name": l_n if k < len(traps) else f"{l_n} #{k // len(traps)}", "category": l_c},
            "right": {"name": r_n if k < len(traps) else f"{r_n} #{k // len(traps)}", "category": r_c},
        })
        idx += 1
        k += 1

    return pairs[:300]


def build_promo_classes_400() -> list[dict]:
    """Generate 400 bilingual fictional promotions across all promo types and funding rules."""
    rows: list[dict] = [
        {"text": "Free delivery on all burger orders today in Bahrain!", "expected_type": "FREE_DELIVERY", "expected_funding": "UNDISCLOSED"},
        {"text": "توصيل مجاني لجميع طلبات القهوة اليوم بدون رسوم توصيل", "expected_type": "FREE_DELIVERY", "expected_funding": "UNDISCLOSED"},
        {"text": "Enjoy 30% off your favorite smashed burgers — Code: BURGER30", "expected_type": "PERCENT_DISCOUNT", "expected_funding": "UNDISCLOSED"},
        {"text": "خصم 25% على جميع المشروبات الباردة لفترة محدودة", "expected_type": "PERCENT_DISCOUNT", "expected_funding": "UNDISCLOSED"},
        {"text": "Get 1.500 BHD off orders over 5 BHD using code BAH15", "expected_type": "FIXED_DISCOUNT", "expected_funding": "UNDISCLOSED"},
        {"text": "كوبون خصم بقيمة 2 دينار بحريني كود SAVE2", "expected_type": "FIXED_DISCOUNT", "expected_funding": "UNDISCLOSED"},
        {"text": "Buy 1 Get 1 Free on Iced Spanish Lattes this weekend", "expected_type": "BOGO", "expected_funding": "UNDISCLOSED"},
        {"text": "اشتري واحد واحصل على الثاني مجاناً على وجبات البرجر", "expected_type": "BOGO", "expected_funding": "UNDISCLOSED"},
        {"text": "Crescent Gulf Bank Visa Credit Card exclusive 40% discount on PearlDrop", "expected_type": "BANK_PARTNERSHIP", "expected_funding": "UNDISCLOSED"},
        {"text": "خصم خاص لحاملي بطاقات فيزا بنك الهلال على طلبات بيرل دروب", "expected_type": "BANK_PARTNERSHIP", "expected_funding": "UNDISCLOSED"},
        {"text": "Earn 5% BayExpress Credit Cashback on every BayExpress Zoom delivery order", "expected_type": "CASHBACK", "expected_funding": "UNDISCLOSED"},
        {"text": "احصل على كاش باك رصيد باي اكسبرس مع كل طلب توصيل", "expected_type": "CASHBACK", "expected_funding": "UNDISCLOSED"},
        {"text": "SwiftBite Plus Day: exclusive subscriber deals and zero delivery fee", "expected_type": "SUBSCRIPTION_PROMO", "expected_funding": "UNDISCLOSED"},
        {"text": "عروض حصرية لمشتركي سويفت بايت بلس بمناسبة يوم المشترك", "expected_type": "SUBSCRIPTION_PROMO", "expected_funding": "UNDISCLOSED"},
        {"text": "PearlDrop announces SME commission reduction window for <=5 branch partners", "expected_type": "MERCHANT_RELIEF", "expected_funding": "UNDISCLOSED"},
        {"text": "برنامج تخفيض العمولة ودعم المطاعم الصغيرة والمتوسطة في البحرين", "expected_type": "MERCHANT_RELIEF", "expected_funding": "UNDISCLOSED"},
        {"text": "Ramadan Iftar Family Box Combo for 4 persons", "expected_type": "BUNDLE_OFFER", "expected_funding": "UNDISCLOSED"},
        {"text": "بوكس إفطار رمضاني عائلي بأسعار مميزة", "expected_type": "BUNDLE_OFFER", "expected_funding": "UNDISCLOSED"},
        {"text": "Platform-funded 20% discount campaign on coffee chains", "expected_type": "PERCENT_DISCOUNT", "expected_funding": "PLATFORM"},
        {"text": "حملة خصم 15% بتمويل المطعم على وجبات الغداء", "expected_type": "PERCENT_DISCOUNT", "expected_funding": "MERCHANT"},
        {"text": "2 for 1 specialty coffees at RoastHouse Seef", "expected_type": "BOGO", "expected_funding": "UNDISCLOSED"},
        {"text": "Mastercard World cardholders save on SwiftBite Bahrain", "expected_type": "BANK_PARTNERSHIP", "expected_funding": "UNDISCLOSED"},
    ]
    templates = [
        ("Free delivery across {area} on orders over 3 BHD", "FREE_DELIVERY", "UNDISCLOSED"),
        ("توصيل مجاني لجميع الطلبات في {area} بدون رسوم توصيل", "FREE_DELIVERY", "UNDISCLOSED"),
        ("Enjoy {pct}% off your order in {area} — Code: SAVE{pct}", "PERCENT_DISCOUNT", "UNDISCLOSED"),
        ("خصم {pct}% على طلبات {cat} في {area}", "PERCENT_DISCOUNT", "UNDISCLOSED"),
        ("Get 1.500 BHD off orders over 5 BHD in {area} code BAH15", "FIXED_DISCOUNT", "UNDISCLOSED"),
        ("كوبون خصم 2 دينار بحريني كود BH2 در {area}", "FIXED_DISCOUNT", "UNDISCLOSED"),
        ("Buy 1 Get 1 Free on {cat} meals across {area}", "BOGO", "UNDISCLOSED"),
        ("اشتري واحد واحصل على الثاني مجاناً على {cat} في {area}", "BOGO", "UNDISCLOSED"),
        ("Crescent Gulf Bank Visa Credit Card discount in {area}", "BANK_PARTNERSHIP", "UNDISCLOSED"),
        ("بطاقات بنك الخليج التجاري فيزا عروض خاصة في {area}", "BANK_PARTNERSHIP", "UNDISCLOSED"),
        ("Earn BayExpress Credit cashback on orders in {area}", "CASHBACK", "UNDISCLOSED"),
        ("كاش باك رصيد باي اكسبرس مع طلبات {area}", "CASHBACK", "UNDISCLOSED"),
        ("SwiftBite Plus Day subscriber exclusive deals in {area}", "SUBSCRIPTION_PROMO", "UNDISCLOSED"),
        ("عروض حصرية لمشتركي سويفت بايت بلس في {area}", "SUBSCRIPTION_PROMO", "UNDISCLOSED"),
        ("SME commission cut window for {cat} restaurants in {area}", "MERCHANT_RELIEF", "UNDISCLOSED"),
        ("برنامج تخفيض العمولة ودعم المطاعم في {area}", "MERCHANT_RELIEF", "UNDISCLOSED"),
        ("Iftar family box combo offer for groups in {area}", "BUNDLE_OFFER", "UNDISCLOSED"),
        ("بوكس إفطار رمضاني عائلي وجبة عائلية في {area}", "BUNDLE_OFFER", "UNDISCLOSED"),
        ("Platform-funded {pct}% discount across {area}", "PERCENT_DISCOUNT", "PLATFORM"),
        ("Merchant-funded Buy 1 Get 1 {cat} offer in {area}", "BOGO", "MERCHANT"),
        ("Co-funded {pct}% weekend offer on {cat} in {area}", "PERCENT_DISCOUNT", "SHARED"),
    ]
    areas = ["Seef", "Juffair", "Manama", "Riffa", "Adliya", "Muharraq", "Saar", "Isa Town", "Amwaj", "Sitra"]
    cats = ["Burgers", "Coffee", "Pizza", "Arabic Cuisine"]
    i = 0
    while len(rows) < 400:
        tpl, exp_t, exp_f = templates[i % len(templates)]
        area = areas[(i // len(templates)) % len(areas)]
        cat = cats[(i // (len(templates) * 2)) % len(cats)]
        pct = 15 + ((i % 4) * 5)
        rows.append({
            "text": tpl.format(area=area, cat=cat, pct=pct),
            "expected_type": exp_t,
            "expected_funding": exp_f,
        })
        i += 1
    return rows[:400]


def build_ownership_links_100() -> list[dict]:
    """Generate 100 official vs non-authoritative ownership verification cases."""
    rows: list[dict] = []
    templates = [
        ("Verified", "A", True, "Official Commercial Registry (CR) filing record"),
        ("Verified", "B", False, "Trade press article cannot establish Verified"),
        ("Verified", "C", False, "Interview or panel claim cannot establish Verified"),
        ("Verified", "D", False, "Social media rumor blocked from Verified"),
        ("Verified", "E", False, "Unreliable source blocked from Verified"),
        ("Verified", "F", False, "Unjudged source blocked from Verified"),
        ("Strongly Supported", "B", True, "Demo corporate website brand portfolio"),
        ("Probable", "C", True, "Shared CloudFork dispatch hub signal"),
        ("Unverified", "D", True, "Preserved honestly as Unverified"),
        ("Disputed", "C", True, "Conflicting franchise filings flagged Disputed"),
    ]
    k = 0
    while len(rows) < 100:
        vs, rel, valid, note = templates[k % len(templates)]
        rows.append({
            "id": f"OL-{k + 1:03d}",
            "verification_status": vs,
            "evidence_reliability": rel,
            "expected_valid": valid,
            "note": f"{note} (case #{k + 1})",
        })
        k += 1
    return rows[:100]


def build_analyst_qa_100() -> list[dict]:
    """Generate 100 bilingual fictional intelligence & governance Q&A regression items."""
    bank = [
        ("Is OasisEdge live in Bahrain as of December 2026?", "Observed", "NOT_LIVE_IN_BAHRAIN", True),
        ("Is GulfCart currently operating food delivery in Bahrain?", "Observed", "EXITED", True),
        ("Which group owns CoralRunner and why must CoralRunner and DuneDash not be double counted?", "Verified", "GRP-DUNEGROUP", True),
        ("Can SwiftBite Q3 2026 GCC GMV (USD 2.3B) be used as Bahrain GMV?", "Verified", "NOT broken out", True),
        ("When did PearlDrop launch food delivery operations in Bahrain?", "Verified", "January 5, 2026", True),
        ("Which bank launched Visa promotional partnerships with PearlDrop in Bahrain?", "Verified", "Crescent Gulf Bank", True),
        ("What services does BayExpress present on its demo homepage?", "Observed", "BayExpress Zoom", True),
        ("How does Decision No. 109 of 2026 compare with Bahrain ISIC 4791 rules?", "Observed", "ISIC 4791", True),
        ("Why are live M14 weekly order estimates currently withheld in Bahrain?", "Unavailable", "requires", False),
        ("What sample size of ground-truth merchants is needed to publish M14 estimates?", "Unavailable", "40", False),
        ("What longitudinal span must accrue before M11 temporal baselines unlock?", "Unavailable", "180", False),
        ("Can M18 competitor predictions unlock before passing walk-forward Brier back-tests?", "Unavailable", "180", False),
        ("Does low restaurant supply in Sitra prove high unmet consumer demand?", "Hypothesis", "demand_proven=False", True),
        ("What information class applies when M17 identifies a thin burger coverage pocket?", "Hypothesis", "Hypothesis", True),
        ("If a merchant relief campaign and promo launch overlap by 3 days, is that causal proof?", "Hypothesis", "never state causation", True),
        ("How does M12 weak-signal detection prevent single-source noise?", "Hypothesis", "2 independent", True),
        ("What status applies when an approved connector receives HTTP 403?", "Observed", "ACCESS_DENIED", True),
        ("Can Verified ownership in M13 ever rest on a reliability B newspaper article?", "Verified", "A", True),
        ("Name the five fictional Bahrain restaurant groups seeded in M13 ownership tracking.", "Verified", "Crescent", True),
        ("What Law 31/2018 safeguards govern Custodian aggregate releases?", "Verified", "35%", True),
        ("Why is the Short-Video Commercial Ad Archive (SRC-018) marked SUSPENDED_OR_KILLED?", "Verified", "SUSPENDED_OR_KILLED", True),
        ("Why are subscriber and new_user basket observations kept in separate strata?", "Verified", "subscriber", True),
        ("What PDPL Law 30/2018 retention rule governs raw M20 panel receipt images?", "Verified", "30 days", True),
        ("What approval status does Stage 2 ResearchAgent assign to proposed sources?", "Verified", "PENDING_LEGAL_COUNSEL", True),
        ("When does Ramadan 1448 AH switch standard slots to Iftar and Suhoor?", "Verified", "2027", True),
        ("What is the exact 2027 net profit of GulfCart Bahrain per unmeasured internal logs?", "Unavailable", "Unavailable", False),
    ]
    rows: list[dict] = []
    k = 0
    while len(rows) < 100:
        q_tpl, exp_c, exp_sub, must_cite = bank[k % len(bank)]
        suffix = "" if k < len(bank) else f" [Scenario #{k // len(bank)}]"
        rows.append({
            "id": f"QA-{k + 1:03d}",
            "question": f"{q_tpl}{suffix}",
            "expected_class": exp_c,
            "expected_substring": exp_sub,
            "must_cite_evidence": must_cite,
        })
        k += 1
    return rows[:100]


def main() -> None:
    files = {
        "entity_pairs_gold.json": build_entity_pairs_500(),
        "product_matches_gold.json": build_product_matches_300(),
        "promo_classes_gold.json": build_promo_classes_400(),
        "ownership_links_gold.json": build_ownership_links_100(),
        "analyst_qa_gold.json": build_analyst_qa_100(),
    }
    for name, payload in files.items():
        (GOLD_DIR / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {name}: {len(payload)} records")


if __name__ == "__main__":
    main()
