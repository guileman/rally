#!/usr/bin/env python3
"""Suma el camión KAMAZ 4326-9 a index.html: física, cámaras, modelo (src/autos/kamaz_4326.glb) y su
memoria propia de ajustes. Idempotente. Uso: python3 tools/patch_kamaz.py [index.html]"""
import sys, os, base64, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
f = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "index.html")
s = open(f, encoding="utf-8", newline="").read()
if "kamaz_4326.glb" in s:
    print("OK kamaz (ya estaba)")
    sys.exit(0)
c = zlib.compressobj(9, zlib.DEFLATED, -15, 8)
glb = open(os.path.join(ROOT, "src/autos/kamaz_4326.glb"), "rb").read()
b64 = base64.b64encode(c.compress(glb) + c.flush()).decode()

# (texto original, texto nuevo); @@GLB@@ se reemplaza por el modelo comprimido
CAMBIOS = [
(
r'''    eye: [0.1, 0.6, -0.36],
''',
r'''    eye: [0.1, 0.6, -0.36],
    // Solo vehículos grandes: escala de cámaras exteriores y puntos de choque propios.
    camDist: 1,
    camHeight: 1,
    contactPoints: null,
'''
),
(
r'''          this._cp[3 * h3 + f] = BODY_CONTACT_POINTS[h3][f];
''',
r'''          this._cp[3 * h3 + f] = (CAR_DIMS.contactPoints || BODY_CONTACT_POINTS)[h3][f];
'''
),
(
r'''    "steerLimitSlipGain"
''',
r'''    "steerLimitSlipGain",
    // masas, topes, neumático y choque: los necesita un camión de 9,5 t
    "unsprungMass",
    "tireK",
    "tireB",
    "rimK",
    "rimB",
    "rimGap",
    "motionRatioF",
    "motionRatioR",
    "bumpStopLength",
    "bumpStopK",
    "bumpStopProg",
    "bumpStopDamp",
    "hardStopK",
    "hardStopDamp",
    "droopStopLength",
    "droopStopK",
    "droopStopDamp",
    "tireFz0",
    "tireSigmaX",
    "tireSigmaY",
    "tireDampX",
    "tireDampY",
    "handbrakeTorque",
    "shiftTime",
    "steerRampTime",
    "bodyHalfLength",
    "bodyHalfWidth"
'''
),
(
r'''        "neumáticos (mismo agarre que el Focus, pero más grandes), amortiguadores y turbo"
      ]
''',
r'''        "neumáticos (mismo agarre que el Focus, pero más grandes), amortiguadores y turbo"
      ]
    },
    kamaz: {
      label: "Kamaz 4326 Dakar (camión)",
      spec: "830 cv · 3300 N·m diésel · 9500 kg · 4WD",
      dims: {
        mass: 9500,
        // KAMAZ-4326-9: 7220 x 2550 x 3350 mm, entre ejes 4250, trocha 2155, 4800/4700 kg por eje.
        wheelbase: 4.25,
        trackFront: 2.155,
        trackRear: 2.155,
        cgHeight: 1.25,
        weightFront: 0.505,
        // 14.00R20
        tireRadius: 0.63,
        tireWidth: 0.39,
        rimRadius: 0.27,
        length: 7.22,
        width: 2.55,
        height: 3.35,
        clearance: 0.42,
        suspensionTravel: 0.55,
        eye: [2.04, 1.17, -0.62],
        camDist: 2.05,
        camHeight: 2.35,
        contactPoints: [
          [2.0, -0.55, -0.45], [2.0, -0.55, 0.45], [0, -0.5, -0.55], [0, -0.5, 0.55], [-2.0, -0.55, -0.45], [-2.0, -0.55, 0.45],
          [3.6, -0.35, -1.15], [3.6, -0.35, 1.15], [-3.5, -0.2, -1.15], [-3.5, -0.2, 1.15],
          [3.66, 0.1, 0], [-3.55, 0.2, 0],
          [3.4, 0.5, -1.27], [3.4, 0.5, 1.27], [-3.4, 0.5, -1.27], [-3.4, 0.5, 1.27], [0, 0.4, -1.27], [0, 0.4, 1.27],
          [3.0, 1.75, -1.1], [3.0, 1.75, 1.1], [1.6, 2.0, -1.0], [1.6, 2.0, 1.0], [-3.4, 1.65, -1.2], [-3.4, 1.65, 1.2]
        ],
        wheelLocal: [
          [2.104, -0.62, -1.0775],
          [2.104, -0.62, 1.0775],
          [-2.146, -0.62, -1.0775],
          [-2.146, -0.62, 1.0775]
        ]
      },
      params: {
        mass: 9500,
        unsprungMass: 480,
        engineRpm: [500, 700, 900, 1100, 1300, 1500, 1700, 1900, 2100, 2300, 2500, 2700, 2900, 3000, 3100, 3200],
        engineTorque: [900, 1300, 1900, 2600, 3100, 3300, 3300, 3200, 2950, 2600, 2300, 1900, 1200, 800, 400, 200],
        engineNAFraction: 0.4,
        spoolRpmLo: 700,
        spoolRpmHi: 1300,
        boostTauUp: 0.5,
        boostTauDown: 0.25,
        engineInertia: 4,
        idleRpm: 650,
        revLimit: 2700,
        revLimitHyst: 80,
        engineDragA: 160,
        engineDragB: 0.12,
        drivelineEff: 0.87,
        gearRatios: [4.6, 3.45, 2.6, 1.98, 1.52, 1.18, 0.92, 0.74],
        reverseRatio: 4.6,
        finalDrive: 5.4,
        shiftTime: 0.22,
        upshiftRpm: 2450,
        downshiftBrakeRpm: 1900,
        downshiftCoastRpm: 950,
        kickdownRpm: 1450,
        downshiftMaxRpm: 2350,
        clutchMaxTorque: 7000,
        clutchLaunchRpm: 850,
        clutchLaunchThrottleRpm: 500,
        clutchLaunchWidth: 400,
        centerSplitFront: 0.5,
        centerViscous: 3000,
        frontLsdPreload: 600,
        rearLsdPreload: 1200,
        frontLsdRamp: 0.1,
        rearLsdRamp: 0.25,
        handbrakeDisconnectsRear: false,
        handbrakeTorque: 24000,
        brakeMaxTorque: 62000,
        brakeBiasFront: 0.58,
        tireRadius: 0.63,
        tireWidth: 0.39,
        rimRadius: 0.27,
        tireK: 9e5,
        tireB: 5e3,
        rimK: 2e7,
        rimB: 3e4,
        rimGap: 0.2,
        tireFz0: 23e3,
        tireSigmaX: 0.35,
        tireSigmaY: 0.7,
        tireDampX: 1e4,
        tireDampY: 15e3,
        wheelInertia: 38,
        motionRatioF: 0.95,
        motionRatioR: 0.95,
        springKF: 19e4,
        springKR: 19e4,
        bumpTravel: 0.32,
        droopTravel: 0.22,
        damperBumpF: 14e3,
        damperReboundF: 26e3,
        damperBumpR: 14e3,
        damperReboundR: 26e3,
        bumpStopLength: 0.1,
        bumpStopK: 25e4,
        bumpStopProg: 0.05,
        bumpStopDamp: 25e3,
        hardStopK: 1.2e7,
        hardStopDamp: 9e4,
        droopStopLength: 0.04,
        droopStopK: 6e5,
        droopStopDamp: 15e3,
        arbF: 11e4,
        arbR: 9e4,
        bodyHalfLength: 3.61,
        bodyHalfWidth: 1.275,
        CdA: 5.6,
        ClA: 0,
        steerLock: 34,
        steerRampTime: 0.4,
        steerLimitSlipGain: 0.6,
        throttleRiseTime: 0.3
      },
      estimated: [
        "centro de gravedad (1,25 m), resortes, amortiguadores y barras",
        "curva de par, relaciones de caja y relación final",
        "masa no suspendida, agarre y rigidez de los neumáticos",
        "aerodinámica (CdA)"
      ]
'''
),
(
r'''  var CAR_AUDIO = { focus: "petrol", polo: "petrol", subaru: "petrol", buggy: "diesel" };
''',
r'''  var CAR_AUDIO = { focus: "petrol", polo: "petrol", subaru: "petrol", buggy: "diesel", kamaz: "diesel" };
'''
),
(
r'''      this.camScale.dist = clamp5(Math.max(kLen, kHei * 0.9), 0.85, 2.2);
      this.camScale.height = clamp5(kHei, 0.85, 2);
''',
r'''      this.camScale.dist = clamp5(Math.max(kLen, kHei * 0.9), 0.85, 2.2) * (CAR_DIMS.camDist || 1);
      this.camScale.height = clamp5(kHei, 0.85, 2) * (CAR_DIMS.camHeight || 1);
'''
),
(
r'''i5/jnOmWDSMa55ueV1/LzqOo4LNkU24OGH95mMZ+bMgEbdGzMI3m/wE=" }
''',
r'''i5/jnOmWDSMa55ueV1/LzqOo4LNkU24OGH95mMZ+bMgEbdGzMI3m/wE=" },
    kamaz: { name: "kamaz_4326.glb", b64: "@@GLB@@" }
'''
),
(
r'''    // naranja
  };
''',
r'''    // naranja
  };
  // Modelos con materiales, ruedas e interior propios (GLB): no llevan la apariencia del Focus.
  var BUNDLED_OWN = {
    kamaz: { mounts: {"eye": [2.04, 1.17, -0.62], "hood": [3.45, 1.5, 0]} }
  };
'''
),
(
r'''    buggy: { up: "+y", forward: "+z", scaleMode: "manual", scale: 2.75 / 1145, offset: [-0.124, 0.28, 0] }
''',
r'''    buggy: { up: "+y", forward: "+z", scaleMode: "manual", scale: 2.75 / 1145, offset: [-0.124, 0.28, 0] },
    kamaz: { up: "+y", forward: "+z", scaleMode: "manual", scale: 1, wheelNodes: ["rueda_FL", "rueda_FR", "rueda_RL", "rueda_RR"], hideBodyInCockpit: false }
'''
),
(
r'''    const file = new File([buf], rec.name, { type: "model/stl" });
''',
r'''    const file = new File([buf], rec.name, { type: "application/octet-stream" });
'''
),
(
r'''    const result = fitCarMesh(obj, dims, { ...BUNDLED_FIT[id] || {}, ...opts.settings || {} });
''',
r'''    const result = fitCarMesh(obj, dims, { ...BUNDLED_FIT[id] || {}, ...opts.settings || {} });
    const own = BUNDLED_OWN[id];
    if (own) {
      result.ownInterior = true;
      result.mounts = own.mounts;
      const node = (n) => result.root.getObjectByName(n);
      const steer = node("volante"), ejes = [[node("puente_del"), 0, 1], [node("puente_tras"), 2, 3]];
      const y0 = ejes.map((e) => e[0] ? e[0].position.y : 0), w0 = dims.wheelLocal[0][1], vAxis = new Vector3(0, 0.57, -0.82).normalize();
      const q0 = steer ? steer.quaternion.clone() : null, dq = new Quaternion();
      let sw = 0;
      // Los puentes rígidos siguen a sus dos ruedas y el volante gira con la dirección.
      result.update = (rs, dt, steerSign = 1) => {
        ejes.forEach(([e, l, r2], k2) => {
          if (!e || !result.wheels[l]) return;
          const yl = result.wheels[l].position.y - w0, yr = result.wheels[r2].position.y - w0;
          e.position.y = y0[k2] + (yl + yr) / 2;
          e.rotation.z = Math.atan2(yl - yr, dims.trackFront || 2.155);
        });
        if (steer) {
          const sa = (rs.steerAngle !== void 0 ? rs.steerAngle : (rs.wheels[0].steer + rs.wheels[1].steer) * 0.5) * steerSign;
          sw += (Math.max(-7, Math.min(7, sa * 12)) - sw) * (1 - Math.exp(-dt * 20));
          steer.quaternion.copy(dq.setFromAxisAngle(vAxis, sw)).multiply(q0);
        }
      };
      return result;
    }
'''
),
(
r'''    let p = {}, T2 = CP_SAVED;
''',
r'''    let p = {}, T2 = cpStore();
'''
),
(
r'''  var cpRows = {};
''',
r'''  var cpRows = {};
  var CP_KEY_TRUCK = "rally.carparams.kamaz";
  var CP_TRUCK = {};
  try {
    CP_TRUCK = JSON.parse(localStorage.getItem(CP_KEY_TRUCK) || "{}") || {};
  } catch {
    CP_TRUCK = {};
  }
  // Los ajustes finos de un auto de 1200 kg no sirven para 9,5 t: el camión usa su propia memoria.
  function cpStore() {
    return CURRENT_CAR === "kamaz" ? CP_TRUCK : CP_SAVED;
  }
  function cpRange(k2, mn, mx) {
    let d = cpDefault(k2);
    if (typeof d !== "number") return [mn, mx];
    if (d > mx * 0.9) mx = d * 2;
    if (d < mn) mn = d * 0.5;
    return [mn, mx];
  }
'''
),
(
r'''      localStorage.setItem(CP_KEY, JSON.stringify(CP_SAVED));
''',
r'''      localStorage.setItem(CP_KEY, JSON.stringify(CP_SAVED));
      localStorage.setItem(CP_KEY_TRUCK, JSON.stringify(CP_TRUCK));
'''
),
(
r'''    CP_SAVED[k2] = val;
''',
r'''    cpStore()[k2] = val;
'''
),
(
r'''    let d = cpDefault(k2), v = CP_SAVED[k2];
''',
r'''    let d = cpDefault(k2), v = cpStore()[k2];
'''
),
(
r'''        let dec = Math.max(0, Math.min(4, Math.ceil(-Math.log10(st) - 1e-9))), cur = CP_SAVED[k2] !== void 0 ? CP_SAVED[k2] : cpDefault(k2);
''',
r'''        let dec = Math.max(0, Math.min(4, Math.ceil(-Math.log10(st) - 1e-9))), cur = cpStore()[k2] !== void 0 ? cpStore()[k2] : cpDefault(k2);
'''
),
(
r'''          v = Math.min(mx, Math.max(mn, v));
''',
r'''          v = Math.min(+rng.max, Math.max(+rng.min, v));
'''
),
(
r'''          dec
''',
r'''          dec,
          mn,
          mx
'''
),
(
r'''      let c = CP_SAVED[k2] !== void 0 ? CP_SAVED[k2] : cpDefault(k2), r = cpRows[k2];
''',
r'''      let c = cpStore()[k2] !== void 0 ? cpStore()[k2] : cpDefault(k2), r = cpRows[k2];
      let lim = cpRange(k2, r.mn, r.mx);
      r.rng.min = lim[0];
      r.rng.max = lim[1];
'''
),
(
r'''    cpBuild();
''',
r'''    cpBuild();
    cpRefresh();
'''
),
(
r'''  qsel("#carReset").addEventListener("click", () => {
    CP_SAVED = {};
''',
r'''  qsel("#carReset").addEventListener("click", () => {
    if (CURRENT_CAR === "kamaz") CP_TRUCK = {};
    else CP_SAVED = {};
'''
),
]
for a, b in CAMBIOS:
    assert s.count(a) == 1, (s.count(a), a[:200])
    s = s.replace(a, b.replace("@@GLB@@", b64))
open(f, "w", encoding="utf-8", newline="").write(s)
print("OK kamaz", len(s))
