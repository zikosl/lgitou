// The 58 wilayas by official number. A later number is shown as a number.

const NAMES: [string, string][] = [
  ["أدرار", "Adrar"], ["الشلف", "Chlef"], ["الأغواط", "Laghouat"],
  ["أم البواقي", "Oum El Bouaghi"], ["باتنة", "Batna"], ["بجاية", "Béjaïa"],
  ["بسكرة", "Biskra"], ["بشار", "Béchar"], ["البليدة", "Blida"],
  ["البويرة", "Bouira"], ["تمنراست", "Tamanrasset"], ["تبسة", "Tébessa"],
  ["تلمسان", "Tlemcen"], ["تيارت", "Tiaret"], ["تيزي وزو", "Tizi Ouzou"],
  ["الجزائر", "Alger"], ["الجلفة", "Djelfa"], ["جيجل", "Jijel"],
  ["سطيف", "Sétif"], ["سعيدة", "Saïda"], ["سكيكدة", "Skikda"],
  ["سيدي بلعباس", "Sidi Bel Abbès"], ["عنابة", "Annaba"], ["قالمة", "Guelma"],
  ["قسنطينة", "Constantine"], ["المدية", "Médéa"], ["مستغانم", "Mostaganem"],
  ["المسيلة", "M'Sila"], ["معسكر", "Mascara"], ["ورقلة", "Ouargla"],
  ["وهران", "Oran"], ["البيض", "El Bayadh"], ["إليزي", "Illizi"],
  ["برج بوعريريج", "Bordj Bou Arréridj"], ["بومرداس", "Boumerdès"],
  ["الطارف", "El Tarf"], ["تندوف", "Tindouf"], ["تيسمسيلت", "Tissemsilt"],
  ["الوادي", "El Oued"], ["خنشلة", "Khenchela"], ["سوق أهراس", "Souk Ahras"],
  ["تيبازة", "Tipaza"], ["ميلة", "Mila"], ["عين الدفلى", "Aïn Defla"],
  ["النعامة", "Naâma"], ["عين تموشنت", "Aïn Témouchent"], ["غرداية", "Ghardaïa"],
  ["غليزان", "Relizane"], ["تيميمون", "Timimoun"],
  ["برج باجي مختار", "Bordj Badji Mokhtar"], ["أولاد جلال", "Ouled Djellal"],
  ["بني عباس", "Béni Abbès"], ["عين صالح", "In Salah"], ["عين قزام", "In Guezzam"],
  ["تقرت", "Touggourt"], ["جانت", "Djanet"], ["المغير", "El M'Ghair"],
  ["المنيعة", "El Meniaa"],
];

export function wilaya(lang: "ar" | "fr" | "en", code: number): string {
  const names = NAMES[code - 1];
  if (!names) return lang === "ar" ? `ولاية ${code}` : `wilaya ${code}`;
  return names[lang === "ar" ? 0 : 1];
}

export const WILAYA_COUNT = NAMES.length;
