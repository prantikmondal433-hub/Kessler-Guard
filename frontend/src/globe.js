// frontend/src/globe.js
// 3D Globe visualization using CesiumJS

import {
  Viewer,
  Cartesian3,
  Cartesian2,
  Color,
  PolylineGlowMaterialProperty,
  Ion,
  Math as CesiumMath,
  HeadingPitchRange,
  BoundingSphere
} from 'cesium';
import 'cesium/Build/Cesium/Widgets/widgets.css';

let viewer = null;
let currentOrbitEntity = null;
let currentSatEntity = null;
let encounterMarkerEntity = null;
let secondarySatEntity = null;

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

  // Initial camera view: angled view of Earth
  viewer.camera.setView({
    destination: Cartesian3.fromDegrees(20.0, 15.0, 18000000.0)
  });

  return viewer;
}

/**
 * Draw or update the satellite orbit as a glowing polyline
 * @param {Array<{lat: number, lon: number, alt_km: number}>} trackPoints
 * @param {string} satName
 */
export function drawOrbit(trackPoints, satName = 'Primary Satellite') {
  if (!viewer || !trackPoints || trackPoints.length === 0) return;

  // Remove previous orbit entity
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

  // Glowing polyline for orbit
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

  // Current satellite position point marker
  const firstPt = trackPoints[0];
  const satPos = Cartesian3.fromDegrees(firstPt.lon, firstPt.lat, (firstPt.alt_km || 400) * 1000);

  currentSatEntity = viewer.entities.add({
    name: satName,
    position: satPos,
    point: {
      pixelSize: 10,
      color: Color.fromCssColorString('#4FC3F7'),
      outlineColor: Color.WHITE,
      outlineWidth: 2
    },
    label: {
      text: satName,
      font: '12px "JetBrains Mono", monospace',
      fillColor: Color.WHITE,
      pixelOffset: new Cartesian2(0, -18),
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
    offset: new HeadingPitchRange(0.0, CesiumMath.toRadians(-35.0), boundingSphere.radius * 2.2),
    duration: 1.8
  });
}

/**
 * Fly to a specific encounter position and show pulsing marker
 */
export function showEncounter(lat, lon, altKm = 400, riskLevel = 'HIGH', label = 'Close Approach') {
  if (!viewer) return;

  if (encounterMarkerEntity) {
    viewer.entities.remove(encounterMarkerEntity);
    encounterMarkerEntity = null;
  }

  const encounterPos = Cartesian3.fromDegrees(lon, lat, altKm * 1000);
  const markerColor = riskLevel === 'HIGH' ? Color.fromCssColorString('#EF4444')
    : riskLevel === 'WATCH' ? Color.fromCssColorString('#F59E0B')
    : Color.fromCssColorString('#22C55E');

  encounterMarkerEntity = viewer.entities.add({
    name: label,
    position: encounterPos,
    point: {
      pixelSize: 14,
      color: markerColor,
      outlineColor: Color.WHITE,
      outlineWidth: 2
    },
    label: {
      text: `⚠ ${label}`,
      font: '13px "JetBrains Mono", monospace',
      fillColor: markerColor,
      pixelOffset: new Cartesian2(0, -22),
      showBackground: true,
      backgroundColor: Color.fromCssColorString('rgba(14, 18, 48, 0.9)')
    }
  });

  viewer.camera.flyTo({
    destination: Cartesian3.fromDegrees(lon, lat, (altKm + 1800) * 1000),
    duration: 1.5
  });
}
