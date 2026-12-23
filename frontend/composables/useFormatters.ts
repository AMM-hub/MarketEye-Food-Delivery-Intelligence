import type { UILang, OperatingMode } from "./useWorkspace";

export function formatPlatformName(id: string | null | undefined, lang: UILang = "en"): string {
  if (!id) return "—";
  const map: Record<string, [string, string]> = {
    "PLAT-BH-SWIFTBITE": ["SwiftBite", "سويفت بايت"],
    "PLAT-BH-DUNEDASH": ["DuneDash", "ديون داش"],
    "PLAT-BH-PEARLDROP": ["PearlDrop", "بيرل دروب"],
    "PLAT-BH-BAYEXPRESS": ["BayExpress", "باي إكسبرس"],
    "PLAT-BH-CORALRUNNER": ["CoralRunner", "كورال رنر"],
    "PLAT-BH-OASISEDGE": ["OasisEdge", "أواسيس إيدج"],
    "PLAT-BH-GULFCART": ["GulfCart", "جلف كارت"],
  };
  const pair = map[id];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return id.replace(/^PLAT-BH-/, "");
}

export function formatSarStatus(status: string | null | undefined, lang: UILang = "en"): string {
  if (!status) return lang === "ar" ? "غير معروف" : "Unknown";
  const map: Record<string, [string, string]> = {
    APPROVED_FOR_PROD: ["Approved", "معتمد للإنتاج"],
    PENDING_LEGAL_COUNSEL: ["Pending Legal Counsel", "بانتظار المستشار القانوني"],
    PENDING_DPIA_AND_AGENCY: ["Pending DPIA & Agency", "بانتظار تقييم الأثر والوكالة"],
    RESTRICTED_SESSION_ONLY: ["Restricted Session", "جلسة مقيدة فقط"],
    SUSPENDED_OR_KILLED: ["Suspended / Blocked", "موقوف / محظور"],
    MISSING: ["Missing Record", "سجل مفقود"],
    SAR_GATE_ACTIVE: ["SAR Gate Active", "بوابة الموافقة نشطة"],
  };
  const pair = map[status] || map[status.replace(/\s+/g, "_").toUpperCase()];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return status.replace(/_/g, " ");
}

export function formatPlatformStatus(status: string | null | undefined, lang: UILang = "en"): string {
  if (!status) return "—";
  const map: Record<string, [string, string]> = {
    LIVE: ["Live", "نشط"],
    PILOT_PENDING: ["Pilot Pending", "تجريبي معلق"],
    NOT_LIVE_IN_BAHRAIN: ["Not Live in BH", "غير نشط بالبحرين"],
    ACQUIRED_CONSOLIDATED: ["Group Consolidated", "مُدمج بالمجموعة"],
  };
  const pair = map[status];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return status.replace(/_/g, " ");
}

export function formatGovernorate(gov: string | null | undefined, lang: UILang = "en"): string {
  if (!gov) return "—";
  const key = gov.toUpperCase();
  const map: Record<string, [string, string]> = {
    CAPITAL: ["Capital", "العاصمة"],
    MUHARRAQ: ["Muharraq", "المحرق"],
    NORTHERN: ["Northern", "الشمالية"],
    SOUTHERN: ["Southern", "الجنوبية"],
  };
  const pair = map[key];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return gov;
}

export function formatDensityTier(tier: string | null | undefined, lang: UILang = "en"): string {
  if (!tier) return "—";
  const map: Record<string, [string, string]> = {
    HIGH_DENSITY: ["High Density", "كثافة عالية"],
    CONTROL: ["Control Zone", "منطقة مرجعية"],
  };
  const pair = map[tier];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return tier.replace(/_/g, " ");
}

export function formatOperatingMode(mode: OperatingMode | string, lang: UILang = "en"): string {
  const map: Record<string, [string, string]> = {
    MODE_A: ["Mode A · Platform", "وضع أ · منصة توصيل"],
    MODE_B: ["Mode B · Restaurant", "وضع ب · مجموعة مطاعم"],
    MODE_C: ["Mode C · Intelligence", "وضع ج · مزود ذكاء سوقي"],
  };
  const pair = map[mode];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return mode;
}

export function formatPromoType(promoType: string | null | undefined, lang: UILang = "en"): string {
  if (!promoType) return "—";
  const map: Record<string, [string, string]> = {
    FREE_DELIVERY: ["Free Delivery", "توصيل مجاني"],
    BANK_CARD_DISCOUNT: ["Bank Card Offer", "عرض بطاقة بنكية"],
    BANK_PARTNERSHIP: ["Bank Partnership", "شراكة بنكية"],
    PERCENT_OFF: ["Percent Discount", "خصم نسبي"],
    PERCENTAGE_DISCOUNT: ["Percent Discount", "خصم نسبي"],
    FLAT_AMOUNT_OFF: ["Flat Discount", "خصم مبلغ ثابت"],
    BUNDLE_COMBO: ["Bundle / Combo", "وجبة عرض"],
    SUBSCRIPTION_PERK: ["Subscription Perk", "ميزة اشتراك"],
    SUBSCRIPTION_PROMO: ["Subscription Offer", "عرض اشتراك"],
    WALLET_CASHBACK: ["Wallet Cashback", "استرداد نقدي"],
    BOGO: ["Buy One Get One", "اشترِ واحداً واحصل على الثاني"],
  };
  const pair = map[promoType];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return promoType
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatFundingSource(source: string | null | undefined, lang: UILang = "en"): string {
  if (!source) return "—";
  const map: Record<string, [string, string]> = {
    PLATFORM: ["Platform Funded", "بتمويل المنصة"],
    MERCHANT: ["Merchant Funded", "بتمويل التاجر"],
    SHARED: ["Co-Funded", "تمويل مشترك"],
    UNDISCLOSED: ["Undisclosed", "غير مُفصح عنه"],
    PLATFORM_FUNDED: ["Platform Funded", "بتمويل المنصة"],
    BANK_PARTNER_FUNDED: ["Bank Partner Funded", "بتمويل شريك بنكي"],
    MERCHANT_FUNDED: ["Merchant Funded", "بتمويل التاجر"],
    CO_FUNDED: ["Co-Funded", "تمويل مشترك"],
    UNVERIFIED_UNDISCLOSED: ["Undisclosed", "غير مُفصح عنه"],
  };
  const pair = map[source];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return source.replace(/_/g, " ");
}

export function formatInfoClass(cls: string | null | undefined, lang: UILang = "en"): string {
  if (!cls) return lang === "ar" ? "غير متاح" : "Unavailable";
  const map: Record<string, [string, string]> = {
    Verified: ["Verified", "موثّق"],
    Observed: ["Observed", "مرصود"],
    "Panel-reported": ["Panel-reported", "مُبلغ من اللجنة"],
    Estimated: ["Estimated", "تقديري"],
    Hypothesis: ["Hypothesis", "فرضية"],
    Prediction: ["Prediction", "تنبؤ"],
    Unavailable: ["Unavailable", "غير متاح"],
  };
  const pair = map[cls];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return cls;
}

export function formatRunStatus(status: string | null | undefined, lang: UILang = "en"): string {
  if (!status) return "—";
  const map: Record<string, [string, string]> = {
    SUCCEEDED_WITH_CHANGES: ["Succeeded (Changes)", "نجح (مع تغييرات)"],
    SUCCEEDED_NO_CHANGE: ["Succeeded (Unchanged)", "نجح (دون تغيير)"],
    SOURCE_UNAVAILABLE: ["Source Unavailable", "المصدر غير متاح"],
    COLLECTION_FAILED: ["Collection Failed", "فشل الجمع"],
    ACCESS_DENIED: ["Access Denied", "مرفوض الصلاحية"],
  };
  const pair = map[status];
  if (pair) return lang === "ar" ? pair[1] : pair[0];
  return status.replace(/_/g, " ");
}

export function formatThresholdCode(code: string, lang: UILang = "en"): string {
  if (code.startsWith("merchants=")) {
    const val = code.split("=")[1] || "0/40";
    return lang === "ar" ? `تجار الحقيقة الأرضية (${val})` : `Ground-Truth Merchants (${val})`;
  }
  if (code.startsWith("categories=")) {
    const val = code.split("=")[1] || "0/4";
    return lang === "ar" ? `فئات المطاعم (${val})` : `Categories Covered (${val})`;
  }
  if (code.startsWith("min_weeks=")) {
    const val = code.split("=")[1] || "0/12";
    return lang === "ar" ? `أسابيع السلسلة الزمنية (${val})` : `History Depth Weeks (${val})`;
  }
  if (code.includes("heldout_80ci_coverage")) {
    return lang === "ar" ? "تغطية الثقة 80% قيد الانتظار" : "80% Calibration Pending";
  }
  return code.replace(/_/g, " ");
}

export function stripBackticks(text: string | null | undefined): string {
  if (!text) return "";
  return text.replace(/`/g, "");
}

export function formatShortDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  return iso.slice(0, 10);
}
