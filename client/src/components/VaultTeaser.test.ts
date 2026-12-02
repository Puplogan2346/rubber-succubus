import { describe, it, expect } from "vitest";
import { DEFAULT_VAULT_LABEL, getVaultLabel } from "./VaultTeaser";
import { vault } from "@/config/site";

describe("VaultTeaser label fallback", () => {
  it("falls back to DEFAULT_VAULT_LABEL when label is undefined, empty, or whitespace-only", () => {
    expect(DEFAULT_VAULT_LABEL).toBe("Unlock the Vault");
    expect(getVaultLabel(undefined)).toBe(DEFAULT_VAULT_LABEL);
    expect(getVaultLabel("")).toBe(DEFAULT_VAULT_LABEL);
    expect(getVaultLabel("   ")).toBe(DEFAULT_VAULT_LABEL);
    expect(getVaultLabel("\t\n")).toBe(DEFAULT_VAULT_LABEL);
  });

  it("trims and preserves configured non-empty labels", () => {
    expect(getVaultLabel("Unlock everything")).toBe("Unlock everything");
    expect(getVaultLabel("  Enter the Vault  ")).toBe("Enter the Vault");
  });

  it("resolves live site-content.json vault.label", () => {
    expect(getVaultLabel(vault.label)).toBe("Unlock everything");
  });
});
