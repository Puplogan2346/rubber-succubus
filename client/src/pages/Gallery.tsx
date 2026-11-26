import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { useLocation } from "wouter";
import { Play, ExternalLink, X, ChevronLeft, ChevronRight } from "lucide-react";
import { m } from "framer-motion";
import PageWrapper from "@/components/PageWrapper";
import Footer from "@/components/Footer";
import Magnetic from "@/components/Magnetic";
import TiltCard from "@/components/TiltCard";
import { galleryItems } from "@/config/site";
import StickyBookCTA from "@/components/StickyBookCTA";
import { usePageMeta } from "@/hooks/usePageMeta";

export default function Gallery() {
  usePageMeta({ title: "Portfolio", description: "Rubber and latex photos and video by Rubber Succubus." });
  const [, navigate] = useLocation();

  // Real photos only — the lightbox navigates within these
  const published = galleryItems.filter((item) => item.src);
  const photos = published.filter((item) => item.type === "photo");
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const touchStartX = useRef<number | null>(null);

  const stepLightbox = (delta: 1 | -1) =>
    setLightboxIndex((i) => (i === null ? i : (i + delta + photos.length) % photos.length));

  // Swipe left/right steps through photos on touch screens
  const onTouchStart = (e: React.TouchEvent) => {
    touchStartX.current = e.touches[0].clientX;
  };
  const onTouchEnd = (e: React.TouchEvent) => {
    if (touchStartX.current === null) return;
    const dx = e.changedTouches[0].clientX - touchStartX.current;
    touchStartX.current = null;
    if (Math.abs(dx) > 50) stepLightbox(dx < 0 ? 1 : -1);
  };

  useEffect(() => {
    if (lightboxIndex === null) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setLightboxIndex(null);
      if (e.key === "ArrowRight") setLightboxIndex((i) => (i === null ? i : (i + 1) % photos.length));
      if (e.key === "ArrowLeft") setLightboxIndex((i) => (i === null ? i : (i - 1 + photos.length) % photos.length));
    };
    document.addEventListener("keydown", onKeyDown);
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [lightboxIndex, photos.length]);

  return (
    <PageWrapper>
      <div className="pb-20 px-6">
        <div className="max-w-6xl mx-auto">
          {/* Header */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.5 }}
            className="pt-12 mb-16"
          >
            <h1 className="heading-shine text-4xl md:text-5xl font-serif italic mb-4">Portfolio</h1>
            <div className="garnet-rule max-w-[50px] mb-6" />
            <p className="text-cream/60 max-w-2xl text-base md:text-lg font-light leading-relaxed">
              {published.length ? "Photos, clips, and custom work I can share here." : "You can see my work on my socials."}
            </p>
          </m.div>

          {/* Gallery Grid - Masonry-style with CSS columns */}
          {published.length > 0 && <div className="columns-1 sm:columns-2 md:columns-3 gap-4 mb-16">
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
                      className="absolute inset-0 w-full h-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
                    />

                  {/* Hover overlay */}
                  <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-300 flex items-end p-4">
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
                    <div className="absolute top-3 right-3 w-7 h-7 bg-red-700/80 rounded-full flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity">
                      <Play className="w-3 h-3 text-white fill-white" />
                    </div>
                  )}
                </TiltCard>
              );

              return (
                <m.div
                  key={item.id}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.06, duration: 0.4 }}
                  className="break-inside-avoid mb-4"
                >
                  {item.type === "video" && item.href ? (
                    <a
                      href={item.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label={item.alt ?? "Watch video"}
                      className="block"
                    >
                      {tile}
                    </a>
                  ) : item.type === "photo" && item.src ? (
                    <button
                      type="button"
                      onClick={() => setLightboxIndex(photos.findIndex((photo) => photo.id === item.id))}
                      aria-label={`View ${item.alt ?? "photo"} full size`}
                      className="block w-full text-left"
                    >
                      {tile}
                    </button>
                  ) : (
                    tile
                  )}
                </m.div>
              );
            })}
          </div>}

          {/* CTA */}
          <m.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            transition={{ duration: 0.5 }}
            className="p-8 md:p-10 border border-red-900/30 bg-gradient-to-br from-red-950/10 to-black/40 rounded-sm text-center"
          >
            <h3 className="text-2xl md:text-3xl font-serif italic mb-4">See more of my work</h3>
            <p className="text-cream/50 mb-8 max-w-lg mx-auto font-light">
              Have something of your own in mind? Take a look at what I shoot.
            </p>
            <div className="flex flex-col sm:flex-row gap-3 justify-center">
              <Magnetic>
                <Button
                  onClick={() => navigate("/connect")}
                  className="btn-sheen bg-red-700 hover:bg-red-600 text-white h-auto min-h-11 w-full whitespace-normal px-4 py-3 font-semibold sm:w-auto"
                >
                  My links
                  <ExternalLink className="w-4 h-4" />
                </Button>
              </Magnetic>
              <Magnetic>
                <Button
                  onClick={() => navigate("/services")}
                  variant="outline"
                  className="border-red-700/60 text-red-400 hover:bg-red-950/30 hover:border-red-600 h-auto min-h-11 w-full whitespace-normal px-4 py-3 transition-all sm:w-auto"
                >
                  See services
                </Button>
              </Magnetic>
            </div>
          </m.div>
        </div>
      </div>

      {/* Lightbox */}
      {lightboxIndex !== null && photos[lightboxIndex] && (
        <m.div
          role="dialog"
          aria-modal="true"
          aria-label={photos[lightboxIndex].alt ?? "Photo"}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ duration: 0.2 }}
          className="fixed inset-0 z-[60] bg-black/95 flex items-center justify-center p-4 md:p-10"
          onClick={() => setLightboxIndex(null)}
          onTouchStart={onTouchStart}
          onTouchEnd={onTouchEnd}
        >
          <button
            type="button"
            autoFocus
            onClick={() => setLightboxIndex(null)}
            aria-label="Close"
            className="absolute top-[calc(1rem+env(safe-area-inset-top))] right-[calc(1rem+env(safe-area-inset-right))] p-2.5 text-cream/75 hover:text-cream transition-colors z-10"
          >
            <X className="w-6 h-6" />
          </button>

          {photos.length > 1 && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                stepLightbox(-1);
              }}
              aria-label="Previous photo"
              className="absolute left-2 md:left-6 p-2 text-cream/60 hover:text-cream transition-colors z-10"
            >
              <ChevronLeft className="w-8 h-8" />
            </button>
          )}

          <figure className="max-w-5xl max-h-full" onClick={(e) => e.stopPropagation()}>
            <m.img
              key={photos[lightboxIndex].id}
              src={photos[lightboxIndex].src}
              alt={photos[lightboxIndex].alt ?? ""}
              initial={{ opacity: 0, scale: 0.96 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.25, ease: "easeOut" }}
              className="max-h-[82vh] w-auto mx-auto object-contain rounded-sm border border-red-900/30"
            />
            {(photos[lightboxIndex].caption ?? photos[lightboxIndex].alt) && (
              <figcaption className="text-center text-sm text-cream/60 font-serif italic mt-4">
                {photos[lightboxIndex].caption ?? photos[lightboxIndex].alt}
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
              className="absolute right-2 md:right-6 p-2 text-cream/60 hover:text-cream transition-colors z-10"
            >
              <ChevronRight className="w-8 h-8" />
            </button>
          )}

          {photos.length > 1 && (
            <p
              aria-hidden="true"
              className="absolute bottom-[calc(1rem+env(safe-area-inset-bottom))] left-1/2 -translate-x-1/2 text-xs tracking-[0.25em] text-cream/50 tabular-nums"
            >
              {lightboxIndex + 1} / {photos.length}
            </p>
          )}
        </m.div>
      )}

      <StickyBookCTA />
      <Footer hasBookingBar />
    </PageWrapper>
  );
}
