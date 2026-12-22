import { ProfileSettings } from "@/components/auth/profile-settings";
import { WeeklyDigestSettings } from "@/components/auth/weekly-digest-settings";

export default function SettingsPage() {
  return (
    <main className="px-page py-10">
      <ProfileSettings />
      <div className="mx-auto mt-8 w-full max-w-3xl">
        <WeeklyDigestSettings />
      </div>
    </main>
  );
}
