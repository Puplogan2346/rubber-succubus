import { m } from "framer-motion";
import { Lock, ExternalLink } from "lucide-react";
import { vault } from "@/config/site";
import { isSafeHttpUrl } from "@/config/urlGuards";

export const DEFAULT_VAULT_LABEL = "Unlock the Vault";

export function getVaultLabel(label: string | undefined): string {
  return label?.trim() || DEFAULT_VAULT_LABEL;
}

const TEASER_TILES = [
  "from-red-950/60 via-red-900/20 to-black",
  "from-black via-red-950/50 to-red-900/20",
  "from-red-900/30 via-black to-red-950/60",
  "from-red-950/40 via-red-900/30 to-black",
];

/**
 * "The Vault" — blurred locked tiles teasing exclusive content, linking to the
 * paid platform. Hidden until `vault.url` is set in site-content.json.
 */
export default function VaultTeaser() {
  const vaultUrl = vault.url.trim();
  if (!vaultUrl || !isSafeHttpUrl(vault.url)) return null;
  const vaultLabel = getVaultLabel(vault.label);

  return (
    <section className="py-20 px-6 border-t border-red-900/15">
      <div className="max-w-5xl mx-auto">
        <m.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="text-center"
        >
          <h2 className="text-3xl md:text-4xl font-serif italic mb-4">The Vault</h2>
          <div aria-hidden="true" className="garnet-rule max-w-[60px] mx-auto mb-6" />
          <p className="text-cream/60 mb-12 font-light max-w-md mx-auto">
            The shiniest work doesn't live here. It's waiting behind the door.
          </p>
        </m.div>

        <div aria-hidden="true" className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-12">
          {TEASER_TILES.map((gradient, i) => (
            <m.div
              key={i}
              initial={{ opacity: 0, y: 20 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: "some" }}
              transition={{ delay: i * 0.08, duration: 0.4 }}
              className="aspect-[3/4] relative border border-red-900/30 rounded-sm overflow-hidden"
            >
              <div className={`absolute inset-0 bg-gradient-to-br ${gradient} blur-[2px] scale-110`} />
              <div className="absolute inset-0 backdrop-blur-[6px] bg-black/20" />
              <div className="absolute inset-0 flex items-center justify-center">
                <Lock className="w-6 h-6 text-red-400/60" />
              </div>
            </m.div>
          ))}
        </div>

        <m.div
          initial={{ opacity: 0 }}
          whileInView={{ opacity: 1 }}
          viewport={{ once: true, amount: "some" }}
          transition={{ duration: 0.5 }}
          className="text-center"
        >
          <a
            href={vaultUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-11 items-center justify-center gap-2 btn-sheen bg-red-700 hover:bg-red-600 text-white px-8 py-3 uppercase tracking-wider font-semibold transition-colors motion-safe:transition-[transform,background-color] motion-safe:hover:scale-[1.03] motion-safe:active:scale-[0.97] rounded-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-2 focus-visible:ring-offset-black"
          >
            <Lock aria-hidden="true" className="w-4 h-4" />
            {vaultLabel}
            <ExternalLink aria-hidden="true" className="w-3.5 h-3.5" />
          </a>
        </m.div>
      </div>
    </section>
  );
}
