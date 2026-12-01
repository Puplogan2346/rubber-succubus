import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Link } from "wouter";
import { Play, ExternalLink, X, ChevronLeft, ChevronRight } from "lucide-react";
import { m } from "framer-motion";
import PageWrapper from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import Magnetic from "@/components/Magnetic";
import TiltCard from "@/components/TiltCard";
import { galleryItems } from "@/config/site";
import { isSafeHref, isSafeHttpUrl } from "@/config/contentSchema";
import { prefetchRoute } from "@/lib/routes";
import StickyBookCTA from "@/components/StickyBookCTA";
import { usePageMeta } from "@/hooks/usePageMeta";

export default function Gallery() {
  usePageMeta({ title: "Portfolio", description: "Rubber and latex photos and video by Rubber Succubus." });

  // Real photos only — the lightbox navigates within these
  const published = galleryItems.filter((item) => item.src && isSafeHref(item.src));
  const photos = published.filter((item) => item.type === "photo");
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const lightboxRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const touchStartX = useRef<number | null>(null);

  const activePhoto =
    lightboxIndex !== null && lightboxIndex >= 0 && lightboxIndex < photos.length
      ? photos[lightboxIndex]
      : null;
  const isLightboxOpen = activePhoto !== null;

  const openLightbox = (photoId: number, trigger: HTMLButtonElement) => {
    const idx = photos.findIndex((photo) => photo.id === photoId);
    if (idx < 0) return;
    triggerRef.current = trigger;
    setLightboxIndex(idx);
  };

  const closeLightbox = () => setLightboxIndex(null);

  const stepLightbox = (delta: 1 | -1) =>
    setLightboxIndex((i) => {
      if (i === null || photos.length === 0) return null;
      return (i + delta + photos.length) % photos.length;
    });

  // Swipe left/right steps through photos on touch screens
  const onTouchStart = (e: React.TouchEvent) => {
    if (photos.length <= 1 || !e.touches[0]) return;
    touchStartX.current = e.touches[0].clientX;
  };
  const onTouchEnd = (e: React.TouchEvent) => {
    if (touchStartX.current === null || !e.changedTouches[0]) return;
    const dx = e.changedTouches[0].clientX - touchStartX.current;
    touchStartX.current = null;
    if (Math.abs(dx) > 50) stepLightbox(dx < 0 ? 1 : -1);
  };

  useEffect(() => {
    if (!isLightboxOpen) return;

    const getFocusable = (): HTMLElement[] => {
      const container = lightboxRef.current;
      if (!container) return [];
      return Array.from(
        container.querySelectorAll<HTMLElement>(
          'button:not(:disabled), [href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'
        )
      ).filter((el) => {
        const cs = getComputedStyle(el);
        return cs.display !== "none" && cs.visibility !== "hidden";
      });
    };

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setLightboxIndex(null);
        return;
      }
      if (e.key === "ArrowRight" && photos.length > 1) {
        e.preventDefault();
        setLightboxIndex((i) => (i === null ? null : (i + 1) % photos.length));
        return;
      }
      if (e.key === "ArrowLeft" && photos.length > 1) {
        e.preventDefault();
        setLightboxIndex((i) => (i === null ? null : (i - 1 + photos.length) % photos.length));
        return;
      }
      if (e.key === "Tab") {
        const focusable = getFocusable();
        if (focusable.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusable[0];
        const last = focusable[focusable.length - 1];
        const active = document.activeElement as HTMLElement | null;
        if (e.shiftKey) {
          if (!active || active === first || !lightboxRef.current?.contains(active)) {
            e.preventDefault();
            last.focus({ preventScroll: true });
          }
        } else if (!active || active === last || !lightboxRef.current?.contains(active)) {
          e.preventDefault();
          first.focus({ preventScroll: true });
        }
      }
    };

    document.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    (closeButtonRef.current ?? getFocusable()[0])?.focus({ preventScroll: true });

    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
      const trigger = triggerRef.current;
      triggerRef.current = null;
      if (trigger && trigger.isConnected) {
        trigger.focus({ preventScroll: true });
      }
    };
  }, [isLightboxOpen, photos.length]);

  return (
    <>
      <PageWrapper>
        <div className="flex-1 pb-20 px-6">
          <div className="max-w-6xl mx-auto">
            {/* Header */}
            <m.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5 }}
              className="pt-12 mb-16"
            >
              <h1 className="heading-shine text-4xl md:text-5xl font-serif italic mb-4">Portfolio</h1>
              <div aria-hidden="true" className="garnet-rule max-w-[50px] mb-6" />
              <p className="text-cream/60 max-w-2xl text-base md:text-lg font-light leading-relaxed">
                {published.length ? "Photos, clips, and custom work I can share here." : "You can see my work on my socials."}
              </p>
            </m.div>

            {/* Gallery Grid - Masonry-style with CSS columns */}
            {published.length > 0 && (
              <div className="columns-1 sm:columns-2 md:columns-3 gap-4 mb-16">
                {published.map((item, i) => {
                  const tile = (
                    <TiltCard
                      maxTilt={4}
                      className={`${item.aspect} border border-red-900/30 bg-red-950/8 overflow-hidden group rounded-sm`}
                    >
                      <img
                        src={item.src}
                        alt={item.alt ?? ""}
                        loading="lazy"
                        decoding="async"
                        className="absolute inset-0 w-full h-full object-cover motion-safe:transition-transform motion-safe:duration-500 motion-safe:group-hover:scale-[1.03]"
                      />

                      {/* Hover / focus overlay */}
                      <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity duration-300 flex items-end p-4">
                        <div className="w-full">
                          <p className="text-xs text-cream/60 mb-1 uppercase tracking-wider">
                            {item.type === "video" ? "Video Content" : "Photography"}
                          </p>
                          <p className="text-sm text-cream/80 font-serif italic">
                            {item.caption ?? item.alt}
                          </p>
                        </div>
                      </div>

                      {/* Video play badge */}
                      {item.type === "video" && (
                        <div
                          aria-hidden="true"
                          className="absolute top-3 right-3 w-7 h-7 bg-red-700/80 rounded-full flex items-center justify-center opacity-100 [@media(hover:hover)]:opacity-0 [@media(hover:hover)]:group-hover:opacity-100 [@media(hover:hover)]:group-focus-within:opacity-100 transition-opacity"
                        >
                          <Play className="w-3 h-3 text-white fill-white" />
                        </div>
                      )}
                    </TiltCard>
                  );

                  const videoHref = item.type === "video" && item.href ? item.href.trim() : "";
                  const isExternalVideo = Boolean(
                    item.type === "video" && item.href && isSafeHttpUrl(item.href)
                  );
                  const isInternalVideo = Boolean(
                    item.type === "video" && item.href && !isExternalVideo && isSafeHref(item.href)
                  );

                  return (
                    <m.div
                      key={item.id}
                      initial={{ opacity: 0, y: 20 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: i * 0.06, duration: 0.4 }}
                      className="break-inside-avoid mb-4"
                    >
                      {isExternalVideo ? (
                        <a
                          href={videoHref}
                          target="_blank"
                          rel="noopener noreferrer"
                          aria-label={item.alt ?? "Watch video"}
                          className="group block rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500"
                        >
                          {tile}
                        </a>
                      ) : isInternalVideo ? (
                        <Link
                          href={videoHref}
                          onMouseEnter={() => prefetchRoute(videoHref)}
                          onFocus={() => prefetchRoute(videoHref)}
                          aria-label={item.alt ?? "Watch video"}
                          className="group block rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500"
                        >
                          {tile}
                        </Link>
                      ) : item.type === "photo" && item.src ? (
                        <button
                          type="button"
                          onClick={(e) => openLightbox(item.id, e.currentTarget)}
                          aria-label={`View ${item.alt ?? "photo"} full size`}
                          className="group block w-full text-left rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500"
                        >
                          {tile}
                        </button>
                      ) : (
                        tile
                      )}
                    </m.div>
                  );
                })}
              </div>
            )}

            {/* CTA */}
            <m.div
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: "some" }}
              transition={{ duration: 0.5 }}
              className="p-8 md:p-10 border border-red-900/30 bg-gradient-to-br from-red-950/10 to-black/40 rounded-sm text-center"
            >
              <h2 className="text-2xl md:text-3xl font-serif italic mb-4">See more of my work</h2>
              <p className="text-cream/65 mb-8 max-w-lg mx-auto font-light">
                Have something of your own in mind? Take a look at what I shoot.
              </p>
              <div className="flex flex-col sm:flex-row gap-3 justify-center">
                <Magnetic className="w-full sm:w-auto">
                  <Button
                    asChild
                    className="btn-sheen bg-red-700 hover:bg-red-600 text-white h-auto min-h-11 w-full whitespace-normal px-4 py-3 font-semibold sm:w-auto"
                  >
                    <Link
                      href="/connect"
                      onMouseEnter={() => prefetchRoute("/connect")}
                      onFocus={() => prefetchRoute("/connect")}
                    >
                      My links
                      <ExternalLink aria-hidden="true" className="w-4 h-4" />
                    </Link>
                  </Button>
                </Magnetic>
                <Magnetic className="w-full sm:w-auto">
                  <Button
                    asChild
                    variant="outline"
                    className="border-red-700/60 text-red-400 hover:bg-red-950/30 hover:border-red-600 h-auto min-h-11 w-full whitespace-normal px-4 py-3 transition-all sm:w-auto"
                  >
                    <Link
                      href="/services"
                      onMouseEnter={() => prefetchRoute("/services")}
                      onFocus={() => prefetchRoute("/services")}
                    >
                      See services
                    </Link>
                  </Button>
                </Magnetic>
              </div>
            </m.div>
          </div>
        </div>

        <Footer hasBookingBar />
      </PageWrapper>

      {/* Lightbox — rendered outside PageWrapper so entrance transform never traps fixed positioning */}
      {isLightboxOpen && activePhoto && (
        <m.div
          ref={lightboxRef}
          role="dialog"
          aria-modal="true"
          aria-label={activePhoto.alt ?? "Photo"}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.2 }}
          className="fixed inset-0 z-[60] bg-black/95 flex items-center justify-center p-4 md:p-10"
          onClick={closeLightbox}
          onTouchStart={onTouchStart}
          onTouchEnd={onTouchEnd}
        >
          <button
            ref={closeButtonRef}
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              closeLightbox();
            }}
            aria-label="Close"
            className="absolute top-[calc(1rem+env(safe-area-inset-top))] right-[calc(1rem+env(safe-area-inset-right))] min-h-11 min-w-11 flex items-center justify-center p-2.5 text-cream/75 hover:text-cream transition-colors z-10"
          >
            <X aria-hidden="true" className="w-6 h-6" />
          </button>

          {photos.length > 1 && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                stepLightbox(-1);
              }}
              aria-label="Previous photo"
              className="absolute left-2 md:left-6 min-h-11 min-w-11 flex items-center justify-center p-2 text-cream/60 hover:text-cream transition-colors z-10"
            >
              <ChevronLeft aria-hidden="true" className="w-8 h-8" />
            </button>
          )}

          <figure className="max-w-5xl max-h-full" onClick={(e) => e.stopPropagation()}>
            <m.img
              key={activePhoto.id}
              src={activePhoto.src}
              alt={activePhoto.alt ?? ""}
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.25, ease: "easeOut" }}
              className="max-h-[82vh] w-auto mx-auto object-contain rounded-sm border border-red-900/30"
            />
            {(activePhoto.caption ?? activePhoto.alt) && (
              <figcaption className="text-center text-sm text-cream/60 font-serif italic mt-4">
                {activePhoto.caption ?? activePhoto.alt}
              </figcaption>
            )}
          </figure>

          {photos.length > 1 && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                stepLightbox(1);
              }}
              aria-label="Next photo"
              className="absolute right-2 md:right-6 min-h-11 min-w-11 flex items-center justify-center p-2 text-cream/60 hover:text-cream transition-colors z-10"
            >
              <ChevronRight aria-hidden="true" className="w-8 h-8" />
            </button>
          )}

          {photos.length > 1 && lightboxIndex !== null && (
            <p
              aria-hidden="true"
              className="absolute bottom-[calc(1rem+env(safe-area-inset-bottom))] left-1/2 -translate-x-1/2 text-xs tracking-[0.25em] text-cream/60 tabular-nums"
            >
              {lightboxIndex + 1} / {photos.length}
            </p>
          )}
        </m.div>
      )}

      <StickyBookCTA />
    </>
  );
}
