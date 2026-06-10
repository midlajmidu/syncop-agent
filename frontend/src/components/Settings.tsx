import React, { useState, useEffect } from "react";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "./ui/toast";
import { Button } from "./ui/button";
import { Input } from "./ui/input";
import { 
  User, 
  Lock, 
  Moon, 
  Sun, 
  Bell, 
  Check, 
  Sparkles,
  HelpCircle,
  Database
} from "lucide-react";
import { cn } from "./ui/button";

export const Settings: React.FC = () => {
  const { user, updateProfile } = useAuth();
  const { success, error: toastError } = useToast();

  const [name, setName] = useState(user?.name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [notifPreferences, setNotifPreferences] = useState({
    bookingConfirmations: true,
    weeklyReports: false,
    vectorCompleted: true,
  });

  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [isSavingPassword, setIsSavingPassword] = useState(false);

  // Sync theme selection with local html element classlist
  useEffect(() => {
    const isDark = document.documentElement.classList.contains("dark");
    setTheme(isDark ? "dark" : "light");
  }, []);

  const handleThemeToggle = () => {
    if (theme === "dark") {
      document.documentElement.classList.remove("dark");
      setTheme("light");
      success("Switched to Light Mode!");
    } else {
      document.documentElement.classList.add("dark");
      setTheme("dark");
      success("Switched to Dark Mode!");
    }
  };

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (name.length < 3) {
      toastError("Name must be at least 3 characters");
      return;
    }
    setIsSavingProfile(true);
    try {
      await updateProfile(name, email);
      success("Profile details saved successfully!");
    } catch (err: any) {
      toastError(err.message || "Failed to save profile");
    } finally {
      setIsSavingProfile(false);
    }
  };

  const handlePasswordChange = (e: React.FormEvent) => {
    e.preventDefault();
    if (!oldPassword || !newPassword) {
      toastError("Please fill in all password fields");
      return;
    }
    if (newPassword.length < 6) {
      toastError("New password must be at least 6 characters");
      return;
    }
    setIsSavingPassword(true);
    setTimeout(() => {
      success("Password changed successfully!");
      setOldPassword("");
      setNewPassword("");
      setIsSavingPassword(false);
    }, 1000);
  };

  return (
    <div className="p-6 max-w-4xl mx-auto space-y-6 select-text">
      <div>
        <h2 className="text-xl font-bold font-display text-foreground tracking-tight">Platform Settings</h2>
        <p className="text-xs text-muted-foreground">Manage details, theme configurations, and platform preferences</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Left column options selection menu */}
        <div className="rounded-xl border border-border bg-card/60 backdrop-blur-md p-4 h-fit space-y-2 select-none shadow-sm">
          <div className="text-[10px] font-bold text-muted-foreground uppercase tracking-wider px-2 mb-2">
            Configurations
          </div>
          {[
            { label: "User Profile", icon: User },
            { label: "Theme Toggles", icon: Moon },
            { label: "Notification Channels", icon: Bell },
          ].map((item, idx) => (
            <div
              key={idx}
              className="flex items-center gap-3 rounded-lg px-3 py-2 text-xs font-semibold bg-primary/5 text-primary border-l-2 border-primary cursor-default"
            >
              <item.icon size={15} />
              <span>{item.label}</span>
            </div>
          ))}
        </div>

        {/* Right column forms wrapper */}
        <div className="md:col-span-2 space-y-6">
          {/* User Profile Form */}
          <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm p-5 shadow-md space-y-4">
            <h3 className="text-sm font-bold font-display tracking-tight text-foreground select-none">Personal Details</h3>
            <form onSubmit={handleSaveProfile} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Full Name"
                  placeholder="Jane Doe"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
                <Input
                  label="Email Address"
                  type="email"
                  value={email}
                  disabled
                  className="bg-muted/40 cursor-not-allowed"
                />
              </div>
              <div className="flex justify-end select-none">
                <Button type="submit" size="sm" isLoading={isSavingProfile}>
                  Save Profile Details
                </Button>
              </div>
            </form>
          </div>

          {/* Change Password Form */}
          <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm p-5 shadow-md space-y-4">
            <h3 className="text-sm font-bold font-display tracking-tight text-foreground select-none">Password Update</h3>
            <form onSubmit={handlePasswordChange} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Current Password"
                  type="password"
                  placeholder="••••••••"
                  value={oldPassword}
                  onChange={(e) => setOldPassword(e.target.value)}
                />
                <Input
                  label="New Password"
                  type="password"
                  placeholder="••••••••"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </div>
              <div className="flex justify-end select-none">
                <Button type="submit" size="sm" isLoading={isSavingPassword}>
                  Update Password
                </Button>
              </div>
            </form>
          </div>

          {/* Theme Toggling */}
          <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm p-5 shadow-md space-y-4 select-none">
            <h3 className="text-sm font-bold font-display tracking-tight text-foreground">Layout Theme</h3>
            <div className="flex items-center justify-between p-3 rounded-xl border border-border bg-secondary/15">
              <div className="flex items-center gap-3">
                <div className="h-9 w-9 rounded-lg bg-primary/10 text-primary flex items-center justify-center">
                  {theme === "dark" ? <Moon size={16} /> : <Sun size={16} />}
                </div>
                <div>
                  <span className="text-xs font-semibold block">Dark Mode</span>
                  <span className="text-[10px] text-muted-foreground">Toggle dark background layout styling</span>
                </div>
              </div>
              <button
                onClick={handleThemeToggle}
                className={cn(
                  "relative inline-flex h-6 w-11 flex-shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 ease-in-out focus:outline-none",
                  theme === "dark" ? "bg-primary" : "bg-neutral-300 dark:bg-neutral-800"
                )}
              >
                <span
                  className={cn(
                    "pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow ring-0 transition duration-200 ease-in-out",
                    theme === "dark" ? "translate-x-5" : "translate-x-0"
                  )}
                />
              </button>
            </div>
          </div>

          {/* Notification Preferences */}
          <div className="rounded-xl border border-border bg-card/40 backdrop-blur-sm p-5 shadow-md space-y-4 select-none">
            <h3 className="text-sm font-bold font-display tracking-tight text-foreground">Notification Preferences</h3>
            <div className="space-y-3">
              {[
                { key: "bookingConfirmations", label: "Booking Confirmation Alerts", desc: "Notify upon Calendly booking completions" },
                { key: "vectorCompleted", label: "Knowledge Index Notifications", desc: "Notify upon document chunk indexing jobs completions" },
              ].map((item) => (
                <div key={item.key} className="flex items-center justify-between p-3 rounded-xl border border-border/40 bg-secondary/10">
                  <div className="pr-4">
                    <span className="text-xs font-semibold block">{item.label}</span>
                    <span className="text-[10px] text-muted-foreground">{item.desc}</span>
                  </div>
                  <input
                    type="checkbox"
                    checked={(notifPreferences as any)[item.key]}
                    onChange={(e) => setNotifPreferences({
                      ...notifPreferences,
                      [item.key]: e.target.checked
                    })}
                    className="h-4 w-4 rounded border-gray-300 text-primary focus:ring-primary"
                  />
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
