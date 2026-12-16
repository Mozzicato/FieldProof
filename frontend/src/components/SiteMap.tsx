"use client";

import { useEffect, useRef } from "react";

export type Pin = { lat: number; lng: number; color: string; label: string; id?: string };

const STYLE = {
  version: 8,
  sources: {
    osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256,
           attribution: "© OpenStreetMap contributors" },
  },
  layers: [{ id: "osm", type: "raster", source: "osm", paint: { "raster-saturation": -0.6, "raster-contrast": -0.05 } }],
} as const;

function circle(lat: number, lng: number, r: number) {
  const pts = [];
  for (let i = 0; i <= 64; i++) {
    const a = (i / 64) * 2 * Math.PI;
    pts.push([lng + (r / (111_320 * Math.cos((lat * Math.PI) / 180))) * Math.cos(a), lat + (r / 110_540) * Math.sin(a)]);
  }
  return { type: "Feature", geometry: { type: "Polygon", coordinates: [pts] }, properties: {} };
}

/** OpenStreetMap / MapLibre site map: approved site + radius, and evidence capture points. */
export default function SiteMap({ center, radius, pins = [], onPick, height = 300, onPinClick }: {
  center: { lat: number; lng: number } | null; radius?: number; pins?: Pin[]; height?: number;
  onPick?: (lat: number, lng: number) => void; onPinClick?: (id: string) => void;
}) {
  const el = useRef<HTMLDivElement>(null);
  const map = useRef<any>(null);
  const markers = useRef<any[]>([]);
  const lib = useRef<any>(null);
  const pickRef = useRef(onPick);
  pickRef.current = onPick;

  useEffect(() => {
    let cancelled = false;
    let instance: any = null;
    import("maplibre-gl").then((m) => {
      if (cancelled || !el.current) return;
      lib.current = (m as any).default || m;
      // The bundler relocates MapLibre's worker; serve it from /public (copied on postinstall).
      lib.current.setWorkerUrl?.("/maplibre-gl-worker.mjs");
      const c = center || { lat: 9.06, lng: 7.49 };
      const mp = new lib.current.Map({ container: el.current, style: STYLE, center: [c.lng, c.lat], zoom: center ? 13 : 5.2,
                                       attributionControl: { compact: true } });
      mp.addControl(new lib.current.NavigationControl({ showCompass: false }), "top-right");
      mp.on("click", (e: any) => pickRef.current?.(+e.lngLat.lat.toFixed(6), +e.lngLat.lng.toFixed(6)));
      instance = mp;
      mp.on("load", () => { if (!cancelled) { map.current = mp; draw(); } });
    });
    return () => {
      cancelled = true;
      map.current = null;
      try { instance?.remove(); } catch { /* map torn down mid-load */ }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function draw() {
    const mp = map.current, L = lib.current;
    if (!mp || !L) return;
    markers.current.forEach((m) => m.remove());
    markers.current = [];
    const src = mp.getSource("site");
    const data = center && radius ? circle(center.lat, center.lng, radius) : { type: "FeatureCollection", features: [] };
    if (src) src.setData(data);
    else {
      mp.addSource("site", { type: "geojson", data });
      mp.addLayer({ id: "site-fill", type: "fill", source: "site", paint: { "fill-color": "#2f6b4f", "fill-opacity": 0.12 } });
      mp.addLayer({ id: "site-line", type: "line", source: "site", paint: { "line-color": "#2f6b4f", "line-width": 1.5, "line-dasharray": [2, 2] } });
    }
    const mk = (lat: number, lng: number, color: string, label: string, id?: string, big?: boolean) => {
      const d = document.createElement("div");
      d.style.cssText = `width:${big ? 16 : 12}px;height:${big ? 16 : 12}px;border-radius:${big ? 2 : 99}px;background:${color};border:2px solid #fffdf8;box-shadow:0 0 0 1px rgba(20,32,43,.5);cursor:pointer`;
      d.title = label;
      if (id && onPinClick) d.onclick = (e) => { e.stopPropagation(); onPinClick(id); };
      markers.current.push(new L.Marker({ element: d }).setLngLat([lng, lat]).setPopup(new L.Popup({ offset: 10, closeButton: false }).setText(label)).addTo(mp));
    };
    if (center) mk(center.lat, center.lng, "#14202b", "Approved project site", undefined, true);
    pins.forEach((p) => mk(p.lat, p.lng, p.color, p.label, p.id));
    const pts = [...(center ? [center] : []), ...pins];
    if (pts.length > 1) {
      const lngs = pts.map((p) => p.lng), lats = pts.map((p) => p.lat);
      mp.fitBounds([[Math.min(...lngs), Math.min(...lats)], [Math.max(...lngs), Math.max(...lats)]], { padding: 50, maxZoom: 15, duration: 0 });
    } else if (center) mp.jumpTo({ center: [center.lng, center.lat], zoom: Math.max(mp.getZoom(), 13) });
  }

  useEffect(draw, [center?.lat, center?.lng, radius, JSON.stringify(pins)]); // eslint-disable-line react-hooks/exhaustive-deps

  return <div ref={el} style={{ height }} className="w-full overflow-hidden rounded-[3px] border border-rule" />;
}
