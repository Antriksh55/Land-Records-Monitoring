/**
 * mapStore — carries the "locate this parcel on the map" intent
 * across page navigation without touching the URL.
 *
 * Usage:
 *   // On ParcelsPage or ParcelDetailPage:
 *   const { setLocateParcel } = useMapStore();
 *   setLocateParcel(parcel._id);
 *   navigate("/map");
 *
 *   // On MapPage:
 *   const { locateParcelId, clearLocate } = useMapStore();
 *   useEffect(() => { if (locateParcelId) { ... } }, [locateParcelId]);
 */
import { create } from "zustand";

export const useMapStore = create((set) => ({
  // The parcel ObjectId (or parcel_id string) to zoom to on the map
  locateParcelId: null,

  // Set by ParcelsPage / ParcelDetailPage before navigating to /map
  setLocateParcel: (id) => set({ locateParcelId: id }),

  // Called by MapPage once it has handled the location request
  clearLocate: () => set({ locateParcelId: null }),
}));
