// frontend/src/globe.js
// 3D Globe visualization using CesiumJS

import {
  Viewer,
  Cartesian3,
  Cartesian2,
  Color,
  PolylineGlowMaterialProperty,
  PolylineDashMaterialProperty,
  Ion,
  Math as CesiumMath,
  HeadingPitchRange,
  BoundingSphere,
  CallbackProperty,
  LabelStyle,
  VerticalOrigin,
  HorizontalOrigin
} from 'cesium';
import 'cesium/Build/Cesium/Widgets/widgets.css';

const GREEN_SATELLITE_SVG =
  'data:image/svg+xml;utf8,' +
  encodeURIComponent(`
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" fill="none">
      <g transform="translate(32 32) rotate(-25)">
        <!-- Left solar wing -->
        <rect x="-28" y="-8" width="16" height="16" rx="2" fill="#22C55E" fill-opacity="0.28" stroke="#4ADE80" stroke-width="2" />
        <line x1="-20" y1="-8" x2="-20" y2="8" stroke="#4ADE80" stroke-width="1.3" />
        <line x1="-28" y1="0" x2="-12" y2="0" stroke="#4ADE80" stroke-width="1.3" />
        <!-- Right solar wing -->
        <rect x="12" y="-8" width="16" height="16" rx="2" fill="#22C55E" fill-opacity="0.28" stroke="#4ADE80" stroke-width="2" />
        <line x1="20" y1="-8" x2="20" y2="8" stroke="#4ADE80" stroke-width="1.3" />
        <line x1="12" y1="0" x2="28" y2="0" stroke="#4ADE80" stroke-width="1.3" />
        <!-- Strut & central spacecraft bus -->
        <line x1="-12" y1="0" x2="12" y2="0" stroke="#86EFAC" stroke-width="2" />
        <rect x="-7" y="-7" width="14" height="14" rx="3" fill="#052E16" stroke="#4ADE80" stroke-width="2.2" />
        <circle cx="0" cy="0" r="2.6" fill="#4ADE80" />
        <!-- Antenna -->
        <line x1="0" y1="7" x2="0" y2="14" stroke="#86EFAC" stroke-width="2" />
        <path d="M -5 14 Q 0 18 5 14" stroke="#4ADE80" stroke-width="2" fill="none" />
      </g>
    </svg>
  `);

let viewer = null;
let currentOrbitEntity = null;
let currentSatEntity = null;
let encounterMarkerEntity = null;
let secondarySatEntity = null;
let missVectorEntity = null;
let currentOrbitPoints = [];

/**
 * Initialize Cesium 3D Globe with a dark cinematic theme and no UI clutter
 */
export function initGlobe(containerId = 'cesiumContainer') {
  const token = import.meta.env.VITE_CESIUM_TOKEN;
  if (token && token.trim()) {
    Ion.defaultAccessToken = token.trim();
  }

  viewer = new Viewer(containerId, {
    animation: false,
    baseLayerPicker: false,
    fullscreenButton: false,
    geocoder: false,
    homeButton: false,
    infoBox: false,
    sceneModePicker: false,
    selectionIndicator: false,
    timeline: false,
    navigationHelpButton: false,
    scene3DOnly: true
  });

  // Dark cinematic styling
  const scene = viewer.scene;
  scene.globe.baseColor = Color.fromCssColorString('#0B1026');
  scene.backgroundColor = Color.fromCssColorString('#05070F');

  if (scene.skyAtmosphere) {
    scene.skyAtmosphere.show = true;
    scene.skyAtmosphere.hueShift = -0.1;
    scene.skyAtmosphere.saturationShift = 0.2;
  }

  // Initial camera view
  viewer.camera.setView({
    destination: Cartesian3.fromDegrees(20.0, 15.0, 18000000.0)
  });

  return viewer;
}

/**
 * Draw or update the satellite orbit as a glowing polyline
 * @param {Array<{lat: number, lon: number, alt_km: number, t_iso?: string}>} trackPoints
 * @param {string} satName
 */
export function drawOrbit(trackPoints, satName = 'Primary Satellite') {
  if (!viewer || !trackPoints || trackPoints.length === 0) return;

  currentOrbitPoints = trackPoints;

  // Clean up previous entities
  clearEncounter();
  if (currentOrbitEntity) {
    viewer.entities.remove(currentOrbitEntity);
    currentOrbitEntity = null;
  }
  if (currentSatEntity) {
    viewer.entities.remove(currentSatEntity);
    currentSatEntity = null;
  }

  const positions = trackPoints.map(pt =>
    Cartesian3.fromDegrees(pt.lon, pt.lat, (pt.alt_km || 400) * 1000)
  );

  // Glowing polyline for orbit track
  currentOrbitEntity = viewer.entities.add({
    name: `${satName} Orbit Track`,
    polyline: {
      positions: positions,
      width: 3.5,
      material: new PolylineGlowMaterialProperty({
        glowPower: 0.3,
        taperPower: 1.0,
        color: Color.fromCssColorString('#4FC3F7') // var(--accent-cyan)
      })
    }
  });

  // Current primary satellite position
  const firstPt = trackPoints[0];
  const satPos = Cartesian3.fromDegrees(firstPt.lon, firstPt.lat, (firstPt.alt_km || 400) * 1000);

  currentSatEntity = viewer.entities.add({
    name: satName,
    position: satPos,
    billboard: {
      image: GREEN_SATELLITE_SVG,
      width: 40,
      height: 40,
      verticalOrigin: VerticalOrigin.CENTER,
      horizontalOrigin: HorizontalOrigin.CENTER
    },
    label: {
      text: satName,
      font: '12px "JetBrains Mono", monospace',
      fillColor: Color.WHITE,
      pixelOffset: new Cartesian2(0, -24),
      showBackground: true,
      backgroundColor: Color.fromCssColorString('rgba(14, 18, 48, 0.85)')
    }
  });

  // Smoothly fly camera to orbit view
  flyToOrbit(positions);
}

/**
 * Fly camera to frame the orbit
 */
export function flyToOrbit(positions) {
  if (!viewer || !positions || positions.length === 0) return;
  const boundingSphere = BoundingSphere.fromPoints(positions);
  viewer.camera.flyToBoundingSphere(boundingSphere, {
    offset: new HeadingPitchRange(0.0, CesiumMath.toRadians(-90.0), boundingSphere.radius * 2.4),
    duration: 1.5
  });
}

/**
 * Clear existing encounter markers
 */
export function clearEncounter() {
  if (!viewer) return;
  if (encounterMarkerEntity) {
    viewer.entities.remove(encounterMarkerEntity);
    encounterMarkerEntity = null;
  }
  if (secondarySatEntity) {
    viewer.entities.remove(secondarySatEntity);
    secondarySatEntity = null;
  }
  if (missVectorEntity) {
    viewer.entities.remove(missVectorEntity);
    missVectorEntity = null;
  }
}

/**
 * Find position on orbit track corresponding to TCA
 */
function getEncounterPosition(tcaIso) {
  if (!currentOrbitPoints || currentOrbitPoints.length === 0) {
    return { lat: 15.0, lon: 30.0, alt_km: 418.0 };
  }

  // If orbit has timestamps, map TCA time modulo orbit duration
  if (tcaIso && currentOrbitPoints[0].t_iso) {
    const tStart = new Date(currentOrbitPoints[0].t_iso).getTime();
    const tEnd = new Date(currentOrbitPoints[currentOrbitPoints.length - 1].t_iso).getTime();
    const duration = Math.max(tEnd - tStart, 90 * 60 * 1000); // at least ~90 min
    const tcaTime = new Date(tcaIso).getTime();

    const elapsed = tcaTime - tStart;
    const modulo = ((elapsed % duration) + duration) % duration;
    const fraction = modulo / duration;
    const targetIdx = Math.min(
      Math.floor(fraction * currentOrbitPoints.length),
      currentOrbitPoints.length - 1
    );
    return currentOrbitPoints[targetIdx];
  }

  // Fallback: pick mid-track
  return currentOrbitPoints[Math.floor(currentOrbitPoints.length / 2)];
}

/**
 * Fly camera to encounter and show pulsing marker + second object
 * @param {Object} conjunction
 */
export function showEncounter(conjunction) {
  if (!viewer || !conjunction) return;

  clearEncounter();

  const encPoint = getEncounterPosition(conjunction.tca_iso);
  const primaryPos = Cartesian3.fromDegrees(
    encPoint.lon,
    encPoint.lat,
    (encPoint.alt_km || 400) * 1000
  );

  // Position for second object slightly offset to visualize encounter & miss distance
  // Offset visually by ~0.8-1.5 degrees in lon/lat so visible in 3D orbit scale
  const offsetLon = encPoint.lon + 0.35;
  const offsetLat = encPoint.lat + 0.25;
  const offsetAltKm = (encPoint.alt_km || 400) + (conjunction.miss_km > 5 ? 10 : 4);
  const secondaryPos = Cartesian3.fromDegrees(offsetLon, offsetLat, offsetAltKm * 1000);

  // Color semantics
  const level = (conjunction.level || 'HIGH').toUpperCase();
  const levelColorHex = level === 'HIGH' ? '#EF4444' : level === 'WATCH' ? '#F59E0B' : '#22C55E';
  const cesiumColor = Color.fromCssColorString(levelColorHex);

  const startTime = Date.now();

  // 1. Pulsing Close-Approach Marker on Primary Satellite
  encounterMarkerEntity = viewer.entities.add({
    name: `Close Approach: ${conjunction.sat_b.name}`,
    position: primaryPos,
    point: {
      pixelSize: new CallbackProperty(() => {
        const t = (Date.now() - startTime) / 1000;
        return 14 + 6 * Math.sin(t * 5); // Smooth pulse 8px to 20px
      }, false),
      color: cesiumColor,
      outlineColor: Color.WHITE,
      outlineWidth: 2
    },
    label: {
      text: `⚠ CLOSE APPROACH (${typeof conjunction.miss_km === 'number' ? conjunction.miss_km.toFixed(2) : conjunction.miss_km} km)\nTCA: ${new Date(conjunction.tca_iso).toUTCString().slice(17, 22)} UTC`,
      font: 'bold 12px "JetBrains Mono", monospace',
      style: LabelStyle.FILL_AND_OUTLINE,
      fillColor: cesiumColor,
      outlineColor: Color.BLACK,
      outlineWidth: 3,
      pixelOffset: new Cartesian2(0, -28),
      showBackground: true,
      backgroundColor: Color.fromCssColorString('rgba(14, 18, 48, 0.9)'),
      backgroundPadding: new Cartesian2(8, 4)
    }
  });

  // 2. Second Object Entity (Target Sat / Debris)
  secondarySatEntity = viewer.entities.add({
    name: conjunction.sat_b.name,
    position: secondaryPos,
    point: {
      pixelSize: 10,
      color: Color.fromCssColorString('#EF4444'),
      outlineColor: Color.fromCssColorString('#FCA5A5'),
      outlineWidth: 1.5
    },
    label: {
      text: `OBJECT B: ${conjunction.sat_b.name} (NORAD ${conjunction.sat_b.norad})\nRel Speed: ${conjunction.rel_speed_kms} km/s`,
      font: '11px "JetBrains Mono", monospace',
      style: LabelStyle.FILL_AND_OUTLINE,
      fillColor: Color.WHITE,
      outlineColor: Color.BLACK,
      outlineWidth: 2,
      pixelOffset: new Cartesian2(0, 26),
      showBackground: true,
      backgroundColor: Color.fromCssColorString('rgba(239, 68, 68, 0.3)'),
      backgroundPadding: new Cartesian2(6, 4)
    }
  });

  // 3. Dashed Encounter Vector connecting sat_a and sat_b
  missVectorEntity = viewer.entities.add({
    name: 'Miss Distance Vector',
    polyline: {
      positions: [primaryPos, secondaryPos],
      width: 2,
      material: new PolylineDashMaterialProperty({
        color: cesiumColor,
        dashLength: 16
      })
    }
  });

  // 4. Smooth camera fly-to centered on both objects
  const midLon = (encPoint.lon + offsetLon) / 2;
  const midLat = (encPoint.lat + offsetLat) / 2;
  viewer.camera.flyTo({
    destination: Cartesian3.fromDegrees(midLon, midLat, ((encPoint.alt_km || 400) + 2800) * 1000),
    orientation: {
      heading: CesiumMath.toRadians(0.0),
      pitch: CesiumMath.toRadians(-90.0),
      roll: 0.0
    },
    duration: 1.5
  });
}
