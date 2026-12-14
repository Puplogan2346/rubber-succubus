import { useEffect } from "react";
import { useLocation } from "wouter";

/** Resets scroll position immediately on every route change. */
export default function ScrollToTop() {
  const [location] = useLocation();

  useEffect(() => {
    try {
      window.scrollTo({ top: 0, left: 0, behavior: "instant" });
    } catch {
      // Safari 14 rejects the "instant" ScrollBehavior enum value (and lacks smooth scroll).
      window.scrollTo(0, 0);
    }
  }, [location]);

  return null;
}
