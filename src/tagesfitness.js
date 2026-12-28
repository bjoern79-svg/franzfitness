/* Tagesfitness: Score und Ansicht. Rohdaten kommen aus TAGESFITNESS. */
const TF_DAYN = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
const TF_DAYL = ["Sonntag", "Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag"];
let tfDay = null, tfHistOpen = false, tfFormelOpen = false;

function tfDays() { return (TAGESFITNESS && TAGESFITNESS.days) || []; }
function tfByDate() {
  const m = {};
  tfDays().forEach(d => { m[d.date] = d; });
  return m;
}
function tfLatestDate() {
  const ds = tfDays();
  return ds.length ? ds[ds.length - 1].date : null;
}
function tfParse(iso) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso || "");
  return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
}
function tfAdd(iso, n) {
  const d = tfParse(iso);
  if (!d) return null;
  d.setDate(d.getDate() + n);
  return ymdStr(d);
}
function tfFmt(iso) {
  const d = tfParse(iso);
  return d ? d.getDate() + "." + (d.getMonth() + 1) + "." : "";
}
function tfFmtL(iso) {
  const d = tfParse(iso);
  return d ? TF_DAYN[d.getDay()] + " " + tfFmt(iso) : "";
}
function tfFmtLong(iso) {
  const d = tfParse(iso);
  return d ? TF_DAYL[d.getDay()] + " " + d.getDate() + "." + (d.getMonth() + 1) + "." : "";
}
function tfClamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
function tfNum(v, digits) {
  if (v == null || !isFinite(v)) return "";
  return Number(v).toFixed(digits).replace(".", ",");
}
function tfInt(v) {
  if (v == null || !isFinite(v)) return "";
  return Math.round(v).toLocaleString("de-DE");
}
function tfSleepHours(day) {
  const m = day && day.sleep && day.sleep.asleepMin;
  return m == null ? null : m / 60;
}
function tfHasStages(day) {
  const st = day && day.sleep && day.sleep.stages;
  if (!st) return false;
  return st.core != null || st.deep != null || st.rem != null;
}
function tfSleepLabel(min) {
  if (min == null) return "Noch nicht erfasst";
  const h = Math.floor(min / 60), m = Math.round(min % 60);
  return h + "h " + m + "m";
}
function tfBasis(map, date, key) {
  const vals = [];
  for (let i = 1; i <= 28; i++) {
    const prev = map[tfAdd(date, -i)];
    if (prev && prev[key] != null && isFinite(prev[key])) vals.push(prev[key]);
  }
  if (vals.length < 7) return { value: null, n: vals.length };
  return { value: vals.reduce((a, b) => a + b, 0) / vals.length, n: vals.length };
}
function tfScore(date) {
  const map = tfByDate();
  const day = map[date];
  if (!day) return null;
  const hrvB = tfBasis(map, date, "hrvMs");
  const rhrB = tfBasis(map, date, "restingBpm");
  const prev = map[tfAdd(date, -1)];
  const trainPrev = prev && prev.exerciseMin != null ? prev.exerciseMin : null;
  const hours = tfSleepHours(day);
  const missing = [];
  if (day.hrvMs == null) missing.push("HRV");
  if (day.restingBpm == null) missing.push("Ruhepuls");
  if (hours == null) missing.push("Schlaf");
  if (hrvB.value == null) missing.push("HRV Basis");
  if (rhrB.value == null) missing.push("Ruhepuls Basis");
  const ready = missing.length === 0;
  let pHrv = null, pRhr = null, pSleep = null, abzug = 0, score = null, status = null, limited = false;
  if (trainPrev != null) abzug = tfClamp((trainPrev - 60) / 10, 0, 8);
  if (ready) {
    pHrv = tfClamp(70 + 100 * (day.hrvMs / hrvB.value - 1), 0, 100);
    pRhr = tfClamp(70 - 5 * (day.restingBpm - rhrB.value), 0, 100);
    pSleep = Math.min(100, 100 * hours / 7.5);
    score = 0.40 * pHrv + 0.25 * pRhr + 0.35 * pSleep - abzug;
    status = score >= 80 ? "Gut erholt" : score >= 60 ? "Normal" : "Vorsicht";
    if (day.restingBpm > rhrB.value + 8 || day.hrvMs < hrvB.value * 0.75) {
      if (status === "Gut erholt") { status = "Normal"; limited = true; }
    }
  }
  return {
    date, day, hrvB, rhrB, trainPrev, hours, missing, ready,
    pHrv, pRhr, pSleep, abzug, score, rounded: score == null ? null : Math.round(score),
    status, limited
  };
}
function tfEnsureDay() {
  const latest = tfLatestDate();
  const q = P.get("tag");
  if (!tfDay) tfDay = (q && tfByDate()[q]) ? q : latest;
  if (!tfByDate()[tfDay]) tfDay = latest;
  return tfDay;
}
function tfStatusClass(status) {
  if (status === "Gut erholt") return "ok";
  if (status === "Vorsicht") return "warn";
  if (status === "Normal") return "mid";
  return "na";
}
function tfBannerText(info) {
  if (!info || !info.ready) return "Für diesen Tag fehlen noch Werte. Sobald HRV, Ruhepuls und Schlaf da sind, erscheint der Score.";
  if (info.status === "Gut erholt") return "Gut erholt, der Tag kann ruhig etwas mehr verlangen";
  if (info.status === "Vorsicht") return "Heute lieber ruhig bleiben und dem Körper Zeit geben";
  return "Alles im grünen Bereich, schön gleichmäßig weiter";
}
function tfAkkuHint(info) {
  if (!info || !info.ready) return "Noch nicht erfasst";
  if (info.rounded >= 80) return "Bereit für den Tag";
  if (info.rounded >= 60) return "Bereit für den Tag";
  return "Heute schonen";
}
function tfHrvHint(info) {
  if (!info || info.day.hrvMs == null) return "Noch nicht erfasst";
  if (info.hrvB.value == null) return "Basis noch nicht bereit";
  const pct = (info.day.hrvMs / info.hrvB.value - 1) * 100;
  if (pct >= 8) return "Über der Basis";
  if (pct <= -8) return "Unter der Basis";
  return "Im normalen Bereich";
}
function tfSleepHint(day) {
  if (!day || !day.sleep || day.sleep.asleepMin == null) return "Noch nicht erfasst";
  if (!tfHasStages(day)) return "Die Dauer zählt für den Score";
  if (day.sleep.asleepMin >= 450) return "Stark aufgetankt";
  if (day.sleep.asleepMin >= 360) return "Solide Nacht";
  return "Schlaf war kurz";
}
function tfActHint(day) {
  if (!day || day.exerciseMin == null) return "Noch nicht erfasst";
  if (day.exerciseMin >= 30) return "Schön in Bewegung";
  if (day.exerciseMin >= 10) return "Leicht in Bewegung";
  return "Noch wenig Bewegung";
}
function tfHrvDelta(info) {
  if (!info || info.day.hrvMs == null || info.hrvB.value == null) return "Noch nicht erfasst";
  const pct = Math.round((info.day.hrvMs / info.hrvB.value - 1) * 100);
  if (pct === 0) return "Genau auf Basis " + tfNum(info.hrvB.value, 1);
  if (pct > 0) return pct + " % über Basis " + tfNum(info.hrvB.value, 1);
  return Math.abs(pct) + " % unter Basis " + tfNum(info.hrvB.value, 1);
}
function tfPlanHint(date) {
  const d = tfParse(date);
  if (!d) return "";
  try {
    const w = weekOf(d);
    if (w < 1 || w > TOTAL) return "";
    const hit = weekSess(w).find(x => same(shownDate(x), d));
    if (hit) return "Im Plan steht heute " + unitName(hit.unit) + ".";
    return "Im Plan ist heute trainingsfrei.";
  } catch (e) { return ""; }
}
function tfRecommend(info) {
  const plan = tfPlanHint(info.date);
  if (!info.ready) return { title: "Tagesempfehlung", text: "Noch nicht alle Werte da. " + (plan || "Sobald der Score steht, folgt die Empfehlung.") };
  if (info.status === "Gut erholt") return { title: "Trainings Highlight", text: (plan ? plan + " " : "") + "Die Erholung ist stark. Technik sauber halten und die Einheit wie geplant machen." };
  if (info.status === "Vorsicht") return { title: "Tagesempfehlung", text: (plan ? plan + " " : "") + "Heute kürzer und lockerer. Spaziergang, Mobility oder eine leichte Einheit reichen." };
  return { title: "Tagesempfehlung", text: (plan ? plan + " " : "") + "Normal belastbar. Gleichmäßig bleiben, genug trinken und die Nacht schützen." };
}
function tfTips(info) {
  const day = info.day;
  const tips = [];
  if (day.hrvMs == null) tips.push({ t: "HRV", d: "Noch nicht erfasst. Die Uhr braucht eine ruhige Messung." });
  else if (info.hrvB.value != null && day.hrvMs < info.hrvB.value * 0.92) tips.push({ t: "HRV", d: "Die HRV liegt unter der Basis. Heute kein Extra Reiz, lieber locker bleiben." });
  else if (info.hrvB.value != null && day.hrvMs > info.hrvB.value * 1.08) tips.push({ t: "HRV", d: "Die HRV liegt über der Basis. Gute Grundlage für die geplante Einheit." });
  else tips.push({ t: "HRV", d: "Die HRV liegt nah an der Basis. Das spricht für einen ruhigen, klaren Tag." });

  if (day.restingBpm == null) tips.push({ t: "Ruhepuls", d: "Noch nicht erfasst." });
  else if (info.rhrB.value != null && day.restingBpm > info.rhrB.value + 3) tips.push({ t: "Ruhepuls", d: "Der Ruhepuls ist etwas höher als die Basis. Mehr Pause und früher schlafen." });
  else tips.push({ t: "Ruhepuls", d: "Der Ruhepuls bleibt nah an der Basis. Das ist ein ruhiges Zeichen." });

  if (!day.sleep || day.sleep.asleepMin == null) tips.push({ t: "Schlaf", d: "Noch nicht erfasst." });
  else if (!tfHasStages(day)) tips.push({ t: "Schlaf", d: "Ohne Phasenaufteilung erfasst. Die Dauer zählt trotzdem für den Score." });
  else if (day.sleep.asleepMin < 390) tips.push({ t: "Schlaf", d: "Die Nacht war kurz. Heute früher runterfahren und Bildschirmzeit senken." });
  else tips.push({ t: "Schlaf", d: "Die Nacht war lang genug. Das Ziel bleibt bei 7 Stunden 30 Minuten." });

  if (day.exerciseMin == null) tips.push({ t: "Aktivität", d: "Noch nicht erfasst." });
  else if (day.exerciseMin >= 45) tips.push({ t: "Aktivität", d: "Schon gut in Bewegung. Abends die Beine hochlegen und genug essen." });
  else tips.push({ t: "Aktivität", d: "Ein Spaziergang bringt den Kreislauf in Gang, ohne den Score zu belasten." });
  return tips;
}
function tfWave(score) {
  const pct = score == null ? 8 : tfClamp(score, 8, 100);
  const y = 92 - pct * 0.72;
  return `<svg class="tfwave" viewBox="0 0 160 110" preserveAspectRatio="none" aria-hidden="true">
    <defs><linearGradient id="tfwg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8b7cff"/><stop offset="1" stop-color="#4d6dff"/></linearGradient></defs>
    <path d="M0 ${y + 10} C 20 ${y - 8}, 40 ${y + 16}, 60 ${y + 4} C 80 ${y - 10}, 100 ${y + 14}, 120 ${y + 2} C 140 ${y - 8}, 150 ${y + 8}, 160 ${y + 4} L160 110 L0 110 Z" fill="url(#tfwg)"/>
  </svg>`;
}
function tfGauge(info) {
  const hrv = info.day.hrvMs;
  const basis = info.hrvB.value;
  let t = 0.5;
  if (hrv != null && basis) t = tfClamp((hrv / basis - 0.7) / 0.6, 0.04, 0.96);
  const ang = Math.PI * (1 - t);
  const cx = 80, cy = 78, r = 58;
  const nx = cx + Math.cos(ang) * (r - 8);
  const ny = cy - Math.sin(ang) * (r - 8);
  return `<svg class="tfgauge" viewBox="0 0 160 96" aria-hidden="true">
    <path d="M22 78 A58 58 0 0 1 138 78" fill="none" stroke="#2a3344" stroke-width="12" stroke-linecap="round"/>
    <path d="M22 78 A58 58 0 0 1 138 78" fill="none" stroke="#7aa2ff" stroke-width="12" stroke-linecap="round" stroke-dasharray="${Math.round(t * 182)} 182"/>
    <polygon points="${cx},${cy - 6} ${nx},${ny} ${cx + 8},${cy}" fill="#d7e4ff" opacity=".9"/>
    <circle cx="${nx}" cy="${ny}" r="5" fill="#fff"/>
    <text x="18" y="94" fill="#8b97a8" font-size="11">tief</text>
    <text x="124" y="94" fill="#8b97a8" font-size="11">hoch</text>
  </svg>`;
}
function tfSleepBar(day) {
  if (!day.sleep || day.sleep.asleepMin == null) return `<div class="tfsleepbar empty"></div>`;
  if (!tfHasStages(day)) {
    return `<div class="tfsleepbar"><i class="unst" style="width:100%"></i><em></em></div>`;
  }
  const st = day.sleep.stages;
  const core = st.core || 0, deep = st.deep || 0, rem = st.rem || 0;
  const sum = Math.max(1, core + deep + rem);
  return `<div class="tfsleepbar">
    <i class="core" style="width:${(core / sum) * 100}%"></i>
    <i class="deep" style="width:${(deep / sum) * 100}%"></i>
    <i class="rem" style="width:${(rem / sum) * 100}%"></i>
    <em></em>
  </div>`;
}
function tfMountain(day) {
  const min = day.exerciseMin == null ? 0 : day.exerciseMin;
  const h = tfClamp(18 + min * 0.7, 18, 62);
  return `<svg class="tfmount" viewBox="0 0 160 80" aria-hidden="true">
    <circle cx="124" cy="18" r="12" fill="#f4f7fb" opacity=".9"/>
    <path d="M0 80 L28 ${80 - h * 0.45} L52 ${80 - h * 0.2} L78 ${80 - h} L104 ${80 - h * 0.35} L132 ${80 - h * 0.55} L160 80 Z" fill="#3a4658"/>
    <path d="M0 80 L36 ${80 - h * 0.25} L70 ${80 - h * 0.7} L98 ${80 - h * 0.3} L128 ${80 - h * 0.5} L160 80 Z" fill="#5b6d86"/>
  </svg>`;
}
function tfDayStrip(selected) {
  const days = tfDays();
  const latest = tfLatestDate();
  const show = days.slice(-8);
  return `<div class="tfdays" role="tablist" aria-label="Tagesauswahl">` + show.map(d => {
    const info = tfScore(d.date);
    const dt = tfParse(d.date);
    const wd = d.date === latest ? "Heute" : TF_DAYN[dt.getDay()];
    const cls = tfStatusClass(info && info.status);
    return `<button type="button" class="tfday${d.date === selected ? " on" : ""}" data-tfday="${d.date}" role="tab" aria-selected="${d.date === selected ? "true" : "false"}">
      <span>${wd}</span><b>${tfFmt(d.date)}</b><i class="${cls}"></i>
    </button>`;
  }).join("") + `</div>`;
}
function vTagesfitness() {
  const date = tfEnsureDay();
  const info = tfScore(date);
  const day = info.day;
  const latest = tfLatestDate();
  const rec = tfRecommend(info);
  const tips = tfTips(info);
  const stand = TAGESFITNESS.standLabel || "";
  const scoreTxt = info.ready ? String(info.rounded) : "Noch nicht erfasst";
  const statusTxt = info.ready ? info.status : "Noch nicht erfasst";
  let h = `<div class="tf">
    <div class="tfhead">
      <div class="tfbrand">Franz Fitness</div>
      <div class="tfstand">Stand ${esc(stand)}</div>
    </div>
    ${tfDayStrip(date)}
    <div class="tfhero">
      <div class="tfheart" aria-hidden="true">
        <svg viewBox="0 0 64 64"><path d="M32 54S8 38 8 22.5 18 8 32 18 56 7 56 22.5 32 54 32 54Z" fill="#8b7cff"/><path d="M20 28h6l3-8 5 16 3-8h7" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </div>
      <div>
        <div class="tfkicker">${date === latest ? "Heute, " : ""}${esc(tfFmtLong(date))} · Status ${esc(statusTxt)}</div>
        <div class="tfhero-title">${esc(tfBannerText(info))}</div>
        <div class="tfscoreline">${info.ready ? "Score " + info.rounded : "Score noch nicht erfasst"}</div>
      </div>
    </div>
    <div class="tfgrid">
      <div class="tfcard tfakku">
        <div class="tftitle">Tagesakku</div>
        ${tfWave(info.rounded)}
        <div class="tfbig">${info.ready ? info.rounded + "%" : "Noch nicht erfasst"}</div>
        <div class="tfsub">${esc(tfAkkuHint(info))}</div>
      </div>
      <div class="tfcard">
        <div class="tftitle">HRV und Balance</div>
        ${tfGauge(info)}
        <div class="tfbig">${day.hrvMs == null ? "Noch nicht erfasst" : day.hrvMs + " ms"}</div>
        <div class="tfsub">${esc(tfHrvDelta(info))}</div>
        <div class="tfsub">${day.restingBpm == null ? "Ruhepuls noch nicht erfasst" : "Ruhepuls " + day.restingBpm + " bpm"}</div>
        <div class="tfsub">${esc(tfHrvHint(info))}</div>
      </div>
      <div class="tfcard">
        <div class="tftitle">Schlaf</div>
        ${tfSleepBar(day)}
        <div class="tfbig">${esc(tfSleepLabel(day.sleep && day.sleep.asleepMin))}</div>
        <div class="tfsub">${tfHasStages(day) ? "Kern " + (day.sleep.stages.core || 0) + " · Tief " + (day.sleep.stages.deep || 0) + " · REM " + (day.sleep.stages.rem || 0) + " Min." : (day.sleep && day.sleep.asleepMin != null ? "Ohne Phasenaufteilung erfasst" : "Noch nicht erfasst")}</div>
        <div class="tfsub">Ziel 7h 30m</div>
        <div class="tfsub">${esc(tfSleepHint(day))}</div>
      </div>
      <div class="tfcard tfakt">
        <div class="tftitle">Aktivität</div>
        ${tfMountain(day)}
        <div class="tfbig">${day.exerciseMin == null ? "Noch nicht erfasst" : day.exerciseMin + " Min."}</div>
        <div class="tfsub">${day.steps == null ? "Schritte noch nicht erfasst" : tfInt(day.steps) + " Schritte"}</div>
        <div class="tfsub">${esc(tfActHint(day))}</div>
      </div>
    </div>
    <div class="tfcard tfreco">
      <div class="tftitle">${esc(rec.title)}</div>
      <div class="tfrecotext">${esc(rec.text)}</div>
    </div>
    <div class="tftips">${tips.map(t => `<div class="tfcard tftip"><div class="tftitle">${esc(t.t)}</div><div class="tfsub">${esc(t.d)}</div></div>`).join("")}</div>
    <button type="button" class="tfcard tffold" data-tfhist aria-expanded="${tfHistOpen ? "true" : "false"}">
      <span>Historie ${tfHistOpen ? "▾" : "▸"}</span>
      <span class="tfsub">Score der letzten Tage</span>
    </button>`;
  if (tfHistOpen) {
    h += `<div class="tfcard tfhist">` + tfDays().slice().reverse().slice(0, 21).map(d => {
      const s = tfScore(d.date);
      const label = s.ready ? s.rounded + " · " + s.status : "Noch nicht erfasst";
      return `<button type="button" class="tfhistrow" data-tfday="${d.date}"><b>${esc(tfFmtL(d.date))}</b><span>${esc(label)}</span></button>`;
    }).join("") + `</div>`;
  }
  h += `<button type="button" class="tfcard tffold" data-tfformel aria-expanded="${tfFormelOpen ? "true" : "false"}">
      <span>Formel Erklärung ${tfFormelOpen ? "▾" : "▸"}</span>
      <span class="tfsub">28 Tage Formel, offen nachgerechnet</span>
    </button>`;
  if (tfFormelOpen) {
    h += `<div class="tfcard tfformel">
      <p>Score = 0,40 mal P HRV plus 0,25 mal P Ruhepuls plus 0,35 mal P Schlaf, danach den Abzug abziehen</p>
      <p>P HRV = clamp(70 plus 100 mal (HRV durch Basis minus 1), 0, 100)</p>
      <p>P Ruhepuls = clamp(70 minus 5 mal (Ruhepuls minus Basis), 0, 100)</p>
      <p>P Schlaf = min(100, 100 mal Schlafdauer in Stunden durch 7,5)</p>
      <p>Abzug = clamp((Trainingsminuten Vortag minus 60) durch 10, 0, 8)</p>
      <p>Basis = Mittelwert der bis zu 28 Vortage, mindestens 7 Tage.</p>
      <p>Status: ab 80 Gut erholt, 60 bis 79 Normal, unter 60 Vorsicht. Gut erholt wird auf Normal begrenzt, wenn der Ruhepuls mehr als 8 bpm über der Basis liegt oder die HRV mehr als 25 % unter der Basis liegt.</p>
      ${info.ready ? `<p>Heute: P HRV ${tfNum(info.pHrv, 1)}, P Ruhepuls ${tfNum(info.pRhr, 1)}, P Schlaf ${tfNum(info.pSleep, 1)}, Abzug ${tfNum(info.abzug, 1)}, Score ${tfNum(info.score, 1)}.</p>` : `<p>Für diesen Tag fehlen Werte: ${esc(info.missing.join(", ") || "unbekannt")}.</p>`}
    </div>`;
  }
  h += `</div>`;
  return h;
}
