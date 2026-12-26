import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";

/** Shows the point being entered and its check-in circle, so the admin can confirm it. */
export default function MapPreview({ latitude, longitude, radius }: {
  latitude: number;
  longitude: number;
  radius: number;
}) {
  const element = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const layer = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!element.current) return;
    const created = L.map(element.current, { scrollWheelZoom: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(created);
    layer.current = L.layerGroup().addTo(created);
    map.current = created;
    return () => {
      created.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    if (!map.current || !layer.current) return;
    const point = L.latLng(latitude, longitude);
    const size = radius > 0 ? radius : 0;
    layer.current.clearLayers();
    // circleMarker needs no image files, unlike the default pin.
    L.circleMarker(point, { radius: 6, color: "#4a2410", fillOpacity: 1 }).addTo(layer.current);
    if (size) L.circle(point, { radius: size, color: "#cf8c14" }).addTo(layer.current);
    // Fit the circle with room around it, without needing the map to be drawn first.
    map.current.fitBounds(point.toBounds(Math.max(size * 3, 300)), { animate: false });
  }, [latitude, longitude, radius]);

  return <div ref={element} className="relative z-0 h-72 w-full rounded-md border border-line" />;
}
