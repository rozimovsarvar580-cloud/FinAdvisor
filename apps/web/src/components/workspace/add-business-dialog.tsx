"use client";

import { BusinessOnboarding } from "@/components/onboarding/business-onboarding";

export function AddBusinessDialog({
  open,
  onClose,
  onCreated
}: {
  open: boolean;
  onClose: () => void;
  onCreated: (businessIds: string[]) => void;
}) {
  if (!open) return null;

  return (
    <BusinessOnboarding
      mode="dialog"
      onBusinessesCreated={onCreated}
      onCancel={onClose}
    />
  );
}
