/** The public site page in the languages of the communities FieldProof serves.
 *  Translations were prepared for this demonstration and should be reviewed by native speakers before a pilot. */
export const LANGS = [
  { code: "en", name: "English" }, { code: "ha", name: "Hausa" }, { code: "yo", name: "Yorùbá" },
  { code: "ig", name: "Igbo" }, { code: "pcm", name: "Pidgin" },
] as const;
export type Lang = (typeof LANGS)[number]["code"];

type Dict = Record<string, string>;

const en: Dict = {
  monitored: "Publicly monitored project", simulated: "Simulated data · fictional demonstration project",
  contract: "Contract value", paid: "Paid so far", paidTag: "PAID", ofContract: "{p} of the contract", howFar: "How far along is it?",
  gap: "The contractor says {r} is complete. Independent inspectors saw {o}, and {v} has been checked and confirmed.",
  match: "What the contractor says ({r}) matches what independent inspectors saw; {v} is confirmed.",
  dashed: "Dashed line: share of the contract already paid.", lastInsp: "Last independent inspection", none: "None yet",
  expected: "Expected completion", overdue: "overdue",
  note: "A gap between what the contractor says and what independent inspectors saw is a reason to look closer, not a finding of wrongdoing.",
  stages: "Stages of the work", due: "due", inspected: "Inspected", notInspected: "Not yet inspected",
  who: "Who is responsible", fundedBy: "Funded by", implementedBy: "Implemented by", builtBy: "Built by",
  monitoredBy: "Independently monitored by", serves: "Who it serves", contractValue: "Contract value",
  nearby: "You live or work nearby?", reportTitle: "Report what you see",
  anon: "You can stay anonymous. Independent monitors review every report; the contractor cannot delete it.",
  placeholder: "What did you see? When? e.g. “No workers on site for three weeks, roof not started.”",
  addPhoto: "Add a photo", addLoc: "Add my location", locAdded: "Location added ✓", finding: "Finding location…",
  locUnavailable: "Location unavailable; that is fine.", optional: "Add your name or phone number (optional)", name: "Name",
  contact: "Phone or email",
  consent: "I agree that the project's monitors may see my name and contact me about this report. They are not shown publicly.",
  send: "Send report", sending: "Sending…", thanks: "Thank you, your report was received",
  thanksBody: "Reference {id}. The project's independent monitors review every report; reports that hold up become part of the project's evidence record.",
  no_work: "No work happening", progress_seen: "Work is progressing", poor_quality: "Poor quality work", facility_in_use: "Facility is in use",
  facility_not_in_use: "Facility not in use", other: "Other",
  says: "Contractor says", saw: "Inspector saw", verified: "Verified",
  phone: "No smartphone or no data? Send {ref} and what you saw by WhatsApp or SMS.", byWhatsapp: "Report on WhatsApp", bySms: "Report by SMS",
  footer: "{n} community reports received · {a} used as evidence · {w} awaiting review.",
  about: "FieldProof keeps what the contractor says, what independent inspectors see and what reviewers confirm apart, so payments follow evidence.",
  aboutLink: "About FieldProof", language: "Language", review: "",
};

const pcm: Dict = {
  monitored: "Project wey people dey watch", simulated: "Na demo data · dis project no real",
  contract: "Money for di contract", paid: "Money wey dem don pay", paidTag: "DEM PAY", ofContract: "{p} of di contract", howFar: "How far di work don reach?",
  gap: "Contractor talk say {r} don finish. Independent inspectors see {o}, and {v} don dey checked and confirmed.",
  match: "Wetin contractor talk ({r}) match wetin independent inspectors see; {v} don dey confirmed.",
  dashed: "Dash-dash line: how much of di contract dem don pay.", lastInsp: "Last time independent people check am", none: "Nobody check am yet",
  expected: "When e suppose finish", overdue: "time don pass",
  note: "If wetin contractor talk no match wetin inspector see, na reason to look well. E no mean say person don do wrong.",
  stages: "Di work, step by step", due: "to finish", inspected: "Dem check am", notInspected: "Dem never check am",
  who: "Who dey responsible", fundedBy: "Who bring di money", implementedBy: "Who dey run am", builtBy: "Who dey build am",
  monitoredBy: "Independent people wey dey check am", serves: "Who e go help", contractValue: "Money for di contract",
  nearby: "You dey live or work near here?", reportTitle: "Tell us wetin you see",
  anon: "You no need give your name. Independent people go check every report; contractor no fit delete am.",
  placeholder: "Wetin you see? When? e.g. “Nobody don work for site for three weeks, roof never start.”",
  addPhoto: "Add picture", addLoc: "Add where I dey", locAdded: "Location don enter ✓", finding: "We dey find where you dey…",
  locUnavailable: "Location no work; e no matter.", optional: "Add your name or phone number (if you want)", name: "Name",
  contact: "Phone or email",
  consent: "I gree make di project monitors see my name and call me about dis report. Dem no go show am for public.",
  send: "Send report", sending: "E dey go…", thanks: "Thank you, we don receive your report",
  thanksBody: "Reference {id}. Independent monitors dey check every report; di ones wey correct go join di project evidence.",
  no_work: "Nobody dey work", progress_seen: "Work dey go on", poor_quality: "Di work no good", facility_in_use: "People dey use am",
  facility_not_in_use: "Nobody dey use am", other: "Something else",
  says: "Contractor talk", saw: "Inspector see", verified: "Confirmed",
  phone: "You no get smartphone or data? Send {ref} plus wetin you see for WhatsApp or SMS.", byWhatsapp: "Report for WhatsApp", bySms: "Report by SMS",
  footer: "{n} report don come · {a} don join evidence · {w} dey wait make dem check am.",
  about: "FieldProof dey keep wetin contractor talk, wetin inspector see and wetin reviewer confirm separate, so payment go follow evidence.",
  aboutLink: "About FieldProof", language: "Language", review: "Dis translation fit get small mistake. Abeg tell us if e no clear.",
};

const ha: Dict = {
  monitored: "Aikin da jama'a ke sa ido a kai", simulated: "Bayanan gwaji · wannan aikin ba na gaske ba ne",
  contract: "Kudin kwangila", paid: "Abin da aka biya zuwa yanzu", paidTag: "AN BIYA", ofContract: "{p} na kwangilar", howFar: "Ina aikin ya kai?",
  gap: "Dan kwangila ya ce an kammala {r}. Masu duba masu zaman kansu sun ga {o}, kuma an tabbatar da {v}.",
  match: "Abin da dan kwangila ya fada ({r}) ya yi daidai da abin da masu duba suka gani; an tabbatar da {v}.",
  dashed: "Layin digo-digo: kason kwangilar da aka riga aka biya.", lastInsp: "Duba na karshe mai zaman kansa", none: "Ba a yi ba tukuna",
  expected: "Ranar da ake sa ran kammalawa", overdue: "lokaci ya wuce",
  note: "Bambanci tsakanin abin da dan kwangila ya fada da abin da masu duba suka gani dalili ne na kara dubawa, ba hujjar laifi ba.",
  stages: "Matakan aikin", due: "kammalawa", inspected: "An duba", notInspected: "Ba a duba ba tukuna",
  who: "Wadanda ke da alhaki", fundedBy: "Mai bayar da kudi", implementedBy: "Mai aiwatarwa", builtBy: "Mai gini",
  monitoredBy: "Mai sa ido mai zaman kansa", serves: "Wadanda zai amfana", contractValue: "Kudin kwangila",
  nearby: "Kana zaune ko aiki a kusa?", reportTitle: "Fada mana abin da ka gani",
  anon: "Ba sai ka bayyana sunanka ba. Masu sa ido masu zaman kansu za su duba kowane rahoto; dan kwangila ba zai iya goge shi ba.",
  placeholder: "Me ka gani? Yaushe? Misali: “Babu ma'aikata a wurin tsawon makonni uku, ba a fara rufin ba.”",
  addPhoto: "Sanya hoto", addLoc: "Sanya wurin da nake", locAdded: "An sanya wuri ✓", finding: "Ana neman wurinka…",
  locUnavailable: "Ba a samu wuri ba; ba komai.", optional: "Sanya sunanka ko lambar waya (ba dole ba)", name: "Suna",
  contact: "Waya ko imel",
  consent: "Na yarda masu sa ido na aikin su ga sunana kuma su tuntube ni game da wannan rahoto. Ba za a nuna wa jama'a ba.",
  send: "Aika rahoto", sending: "Ana aikawa…", thanks: "Na gode, an karbi rahotonka",
  thanksBody: "Lamba {id}. Masu sa ido masu zaman kansu suna duba kowane rahoto; wadanda suka tabbata za su shiga cikin shaidar aikin.",
  no_work: "Babu aiki", progress_seen: "Ana aiki", poor_quality: "Aiki mara kyau", facility_in_use: "Ana amfani da shi",
  facility_not_in_use: "Ba a amfani da shi", other: "Wani abu daban",
  says: "Dan kwangila ya ce", saw: "Mai duba ya gani", verified: "An tabbatar",
  phone: "Ba ka da wayar zamani ko data? Aika {ref} da abin da ka gani ta WhatsApp ko SMS.", byWhatsapp: "Aika ta WhatsApp", bySms: "Aika ta SMS",
  footer: "An karbi rahotanni {n} · {a} sun zama shaida · {w} suna jiran dubawa.",
  about: "FieldProof yana raba abin da dan kwangila ya fada, abin da masu duba suka gani da abin da aka tabbatar, domin biya ya bi shaida.",
  aboutLink: "Game da FieldProof", language: "Harshe", review: "Fassarar na iya samun kuskure; don Allah a sanar da mu.",
};

const yo: Dict = {
  monitored: "Iṣẹ́ àkànṣe tí gbogbo ènìyàn ń ṣọ́", simulated: "Dátà àpẹẹrẹ · iṣẹ́ yìí kì í ṣe gidi",
  contract: "Iye owó àdéhùn", paid: "Owó tí wọ́n ti san", paidTag: "TI SAN", ofContract: "{p} nínú àdéhùn náà", howFar: "Ibo ni iṣẹ́ náà dé?",
  gap: "Agbaṣẹ́ṣe sọ pé {r} ti parí. Àwọn olùṣàyẹ̀wò aláìlábòsí rí {o}, wọ́n sì ti fìdí {v} múlẹ̀.",
  match: "Ohun tí agbaṣẹ́ṣe sọ ({r}) bá ohun tí àwọn olùṣàyẹ̀wò rí mu; wọ́n ti fìdí {v} múlẹ̀.",
  dashed: "Ìlà onídánu: ìpín àdéhùn tí wọ́n ti san.", lastInsp: "Àyẹ̀wò aláìlábòsí tó kẹ́yìn", none: "Kò tíì sí",
  expected: "Ọjọ́ tí wọ́n retí pé yóò parí", overdue: "àkókò ti kọjá",
  note: "Ìyàtọ̀ láàrin ohun tí agbaṣẹ́ṣe sọ àti ohun tí olùṣàyẹ̀wò rí jẹ́ ìdí láti wò ó dáadáa, kì í ṣe ẹ̀rí ìwà àìtọ́.",
  stages: "Àwọn ìpele iṣẹ́ náà", due: "ìparí", inspected: "Wọ́n ṣàyẹ̀wò", notInspected: "Wọn kò tíì ṣàyẹ̀wò",
  who: "Àwọn tó ní ojúṣe", fundedBy: "Ẹni tó pèsè owó", implementedBy: "Ẹni tó ń ṣàkóso", builtBy: "Ẹni tó ń kọ́ ọ",
  monitoredBy: "Olùṣàyẹ̀wò aláìlábòsí", serves: "Àwọn tí yóò jàǹfààní", contractValue: "Iye owó àdéhùn",
  nearby: "Ṣé o ń gbé tàbí ṣiṣẹ́ nítòsí?", reportTitle: "Sọ ohun tí o rí fún wa",
  anon: "O kò ní láti sọ orúkọ rẹ. Àwọn olùṣàyẹ̀wò aláìlábòsí yóò wo gbogbo ìròyìn; agbaṣẹ́ṣe kò lè pa á rẹ́.",
  placeholder: "Kí ni o rí? Nígbà wo? Àpẹẹrẹ: “Kò sí òṣìṣẹ́ níbẹ̀ fún ọ̀sẹ̀ mẹ́ta, wọn kò tíì bẹ̀rẹ̀ òrùlé.”",
  addPhoto: "Fi àwòrán kún un", addLoc: "Fi ibi tí mo wà kún un", locAdded: "A ti fi ibi kún un ✓", finding: "À ń wá ibi tí o wà…",
  locUnavailable: "A kò rí ibi náà; kò burú.", optional: "Fi orúkọ tàbí nọ́ńbà fóònù rẹ kún un (kò pọn dandan)", name: "Orúkọ",
  contact: "Fóònù tàbí ímeèlì",
  consent: "Mo gbà kí àwọn olùṣàyẹ̀wò iṣẹ́ náà rí orúkọ mi kí wọ́n sì kàn sí mi nípa ìròyìn yìí. Wọn kò ní fi hàn ní gbangba.",
  send: "Fi ìròyìn ránṣẹ́", sending: "Ó ń lọ…", thanks: "A dúpẹ́, a ti gba ìròyìn rẹ",
  thanksBody: "Nọ́ńbà {id}. Àwọn olùṣàyẹ̀wò aláìlábòsí ń wo gbogbo ìròyìn; àwọn tó bá jẹ́ òótọ́ yóò di ẹ̀rí iṣẹ́ náà.",
  no_work: "Kò sí iṣẹ́ tó ń lọ", progress_seen: "Iṣẹ́ ń lọ", poor_quality: "Iṣẹ́ kò dára", facility_in_use: "Wọ́n ń lò ó",
  facility_not_in_use: "Wọn kò lò ó", other: "Ohun mìíràn",
  says: "Agbaṣẹ́ṣe sọ", saw: "Olùṣàyẹ̀wò rí", verified: "Ó ti dájú",
  phone: "O kò ní fóònù ìgbàlódé tàbí dátà? Fi {ref} àti ohun tí o rí ránṣẹ́ lórí WhatsApp tàbí SMS.", byWhatsapp: "Fi ránṣẹ́ lórí WhatsApp", bySms: "Fi ránṣẹ́ nípa SMS",
  footer: "Ìròyìn {n} ti dé · {a} ti di ẹ̀rí · {w} ń dúró de àyẹ̀wò.",
  about: "FieldProof ń ya ohun tí agbaṣẹ́ṣe sọ, ohun tí olùṣàyẹ̀wò rí àti ohun tí a fìdí rẹ̀ múlẹ̀ sọ́tọ̀, kí ìsanwó lè tẹ̀lé ẹ̀rí.",
  aboutLink: "Nípa FieldProof", language: "Èdè", review: "Ìtúmọ̀ yìí lè ní àṣìṣe; jọ̀wọ́ sọ fún wa.",
};

const ig: Dict = {
  monitored: "Ọrụ ọha na-ele anya", simulated: "Data ngosi · ọrụ a abụghị nke ezi",
  contract: "Ego nkwekọrịta", paid: "Ego a kwụọla", paidTag: "AKWỤỌLA", ofContract: "{p} nke nkwekọrịta ahụ", howFar: "Ebee ka ọrụ a ruru?",
  gap: "Onye ọrụ nkwekọrịta kwuru na {r} agwụla. Ndị nyocha nọọrọ onwe ha hụrụ {o}, ma e mesiela {v} ike.",
  match: "Ihe onye ọrụ nkwekọrịta kwuru ({r}) dabara na ihe ndị nyocha hụrụ; e mesiela {v} ike.",
  dashed: "Ahịrị ntụpọ: òkè nkwekọrịta a kwụọla.", lastInsp: "Nyocha ikpeazụ nọọrọ onwe ya", none: "Ọ dịbeghị",
  expected: "Mgbe a tụrụ anya ka ọ gwụ", overdue: "oge agafeela",
  note: "Ọdịiche dị n'etiti ihe onye ọrụ nkwekọrịta kwuru na ihe ndị nyocha hụrụ bụ ihe kpatara ileba anya nke ọma, ọ bụghị akaebe na e mere ihe ọjọọ.",
  stages: "Usoro ọrụ ahụ", due: "njedebe", inspected: "E nyochara ya", notInspected: "E nyochabeghị ya",
  who: "Ndị na-ahụ maka ya", fundedBy: "Onye nyere ego", implementedBy: "Onye na-eme ya", builtBy: "Onye na-ewu ya",
  monitoredBy: "Onye nyocha nọọrọ onwe ya", serves: "Ndị ọ ga-abara uru", contractValue: "Ego nkwekọrịta",
  nearby: "Ị bi ma ọ bụ na-arụ ọrụ nso ebe a?", reportTitle: "Gwa anyị ihe ị hụrụ",
  anon: "Ọ dịghị mkpa ịkọ aha gị. Ndị nyocha nọọrọ onwe ha ga-elele akụkọ ọ bụla; onye ọrụ nkwekọrịta enweghị ike ihichapụ ya.",
  placeholder: "Gịnị ka ị hụrụ? Olee mgbe? Ihe atụ: “Ọ dịghị onye ọrụ nọ ebe ahụ izu atọ, ha amalitebeghị elu ụlọ.”",
  addPhoto: "Tinye foto", addLoc: "Tinye ebe m nọ", locAdded: "Etinyela ebe ✓", finding: "Anyị na-achọ ebe ị nọ…",
  locUnavailable: "Achọtaghị ebe; ọ dịghị nsogbu.", optional: "Tinye aha gị ma ọ bụ nọmba ekwentị (ọ bụghị iwu)", name: "Aha",
  contact: "Ekwentị ma ọ bụ email",
  consent: "Ekwere m ka ndị nyocha ọrụ a hụ aha m ma kpọtụrụ m gbasara akụkọ a. A gaghị egosi ya ọha.",
  send: "Zipu akụkọ", sending: "Ọ na-aga…", thanks: "Daalụ, anyị natara akụkọ gị",
  thanksBody: "Nọmba {id}. Ndị nyocha nọọrọ onwe ha na-elele akụkọ ọ bụla; ndị ziri ezi ga-aghọ akaebe ọrụ ahụ.",
  no_work: "Ọ dịghị ọrụ na-aga", progress_seen: "Ọrụ na-aga", poor_quality: "Ọrụ adịghị mma", facility_in_use: "A na-eji ya",
  facility_not_in_use: "A naghị eji ya", other: "Ihe ọzọ",
  says: "Onye ọrụ kwuru", saw: "Onye nyocha hụrụ", verified: "E mesiri ike",
  phone: "Ị nweghị ekwentị smart ma ọ bụ data? Zipu {ref} na ihe ị hụrụ site na WhatsApp ma ọ bụ SMS.", byWhatsapp: "Zipu na WhatsApp", bySms: "Zipu na SMS",
  footer: "Akụkọ {n} abatala · {a} aghọọla akaebe · {w} na-eche nyocha.",
  about: "FieldProof na-ekewa ihe onye ọrụ nkwekọrịta kwuru, ihe ndị nyocha hụrụ na ihe e mesiri ike, ka ịkwụ ụgwọ soro akaebe.",
  aboutLink: "Banyere FieldProof", language: "Asụsụ", review: "Ntụgharị a nwere ike inwe mperi; biko gwa anyị.",
};

const DICTS: Record<Lang, Dict> = { en, ha, yo, ig, pcm };

export function translator(lang: Lang) {
  const d = DICTS[lang] || en;
  return (key: string, vars: Record<string, string | number> = {}) =>
    (d[key] ?? en[key] ?? key).replace(/\{(\w+)\}/g, (_, k) => String(vars[k] ?? ""));
}

export function initialLang(): Lang {
  if (typeof window === "undefined") return "en";
  const q = new URLSearchParams(window.location.search).get("lang");
  const saved = localStorage.getItem("fieldproof.lang");
  const nav = (navigator.language || "").slice(0, 2);
  const pick = q || saved || (["ha", "yo", "ig"].includes(nav) ? nav : "en");
  return (LANGS.some((l) => l.code === pick) ? pick : "en") as Lang;
}
