import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertTriangle, Camera, LogOut, Save } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { ConfirmationModal } from '../../components/common/ConfirmationModal';
import {
  fetchIntegrationStatusApi,
  fetchMyProviderProfileApi,
  fetchProfileApi,
  updateProfileApi,
} from '../../services/ecosystemApi';
import { IntegrationStatusResponse, ProviderAccount, ShipmentTransportMode } from '../../types';
import { ROLE_LABELS } from '../../utils/formatters';

const CARGO_CATEGORY_OPTIONS = [
  'Agricultural & Food Products',
  'Perishable Cargo',
  'Temperature-Controlled Cargo',
  'Dangerous Goods',
  'Fragile Cargo',
  'General Cargo',
  'Industrial Machinery & Components',
  'Pharmaceuticals & Medical Supplies',
  'Textiles & Apparel',
  'Electronics & Energy Systems',
  'Chemicals & Specialty Materials',
];

function splitCsv(raw: string): string[] {
  return raw
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
}

export const SettingsPage: React.FC = () => {
  const { user, updateProfile, logout, addToast } = useApp();
  const navigate = useNavigate();
  const isProviderRole = user.role !== 'exporter' && user.role !== 'admin';

  const [name, setName] = useState(user.name);
  const [title, setTitle] = useState(user.title);
  const [company, setCompany] = useState(user.company);
  const [email, setEmail] = useState(user.email);
  const [phone, setPhone] = useState(user.phone);
  const [location, setLocation] = useState(user.location);
  const [timezone, setTimezone] = useState(user.timezone);
  const [dateFormat, setDateFormat] = useState(user.dateFormat);
  const [notifications, setNotifications] = useState(user.notifications);
  const [avatarPreview, setAvatarPreview] = useState<string | undefined>(user.avatarUrl);
  const [logoutConfirmOpen, setLogoutConfirmOpen] = useState(false);
  const [integrationHealth, setIntegrationHealth] = useState<IntegrationStatusResponse | null>(null);
  const [providerProfile, setProviderProfile] = useState<ProviderAccount | null>(null);
  const [supportedModes, setSupportedModes] = useState<ShipmentTransportMode[]>(['SEA_FREIGHT']);
  const [supportedCargoTypes, setSupportedCargoTypes] = useState<string[]>([]);
  const [serviceLocationsText, setServiceLocationsText] = useState('');
  const [tradeLanesText, setTradeLanesText] = useState('');
  const [servicesOfferedText, setServicesOfferedText] = useState('');
  const [specialHandlingText, setSpecialHandlingText] = useState('');
  const [maxCapacityKg, setMaxCapacityKg] = useState('');
  const [isAvailable, setIsAvailable] = useState(true);
  const [availabilityNote, setAvailabilityNote] = useState('');
  const [savingCapabilities, setSavingCapabilities] = useState(false);

  useEffect(() => {
    fetchIntegrationStatusApi()
      .then(setIntegrationHealth)
      .catch(() => setIntegrationHealth(null));
  }, []);

  useEffect(() => {
    fetchProfileApi(user.id, user.role)
      .then((session) => {
        const u = session.user;
        setName(u.name || user.name);
        setTitle(u.title || user.title);
        setCompany(u.company || user.company);
        setPhone(u.phone || '');
        setLocation(u.location || '');
        const uAny = u as unknown as Record<string, unknown>;
        if (typeof uAny.timezone === 'string' && uAny.timezone) {
          setTimezone(uAny.timezone);
        }
        if (typeof uAny.date_format === 'string' && uAny.date_format) {
          setDateFormat(uAny.date_format as 'DD MMM YYYY' | 'YYYY-MM-DD' | 'MM/DD/YYYY');
        }
        if (uAny.notification_preferences && typeof uAny.notification_preferences === 'object') {
          setNotifications((prev) => ({
            ...prev,
            ...(uAny.notification_preferences as Partial<typeof prev>),
          }));
        }
        if (session.provider) {
          const prov = session.provider;
          setProviderProfile(prov);
          setSupportedModes(prov.supported_modes?.length ? prov.supported_modes : ['SEA_FREIGHT']);
          setSupportedCargoTypes(prov.supported_cargo_types ?? []);
          const locs = prov.service_locations?.length
            ? prov.service_locations
            : prov.operating_regions ?? [];
          setServiceLocationsText(locs.join(', '));
          setTradeLanesText((prov.trade_lanes ?? []).join(', '));
          setServicesOfferedText((prov.services_offered ?? []).join(', '));
          setSpecialHandlingText((prov.special_handling_capabilities ?? []).join(', '));
          setMaxCapacityKg(prov.max_vehicle_capacity_kg ? String(prov.max_vehicle_capacity_kg) : '');
          setIsAvailable(prov.is_available);
          setAvailabilityNote(prov.availability_note ?? '');
        }
      })
      .catch(() => {
        if (!isProviderRole) return;
        fetchMyProviderProfileApi(user.id, user.role)
          .then((prov) => setProviderProfile(prov))
          .catch(() => setProviderProfile(null));
      });
  }, [isProviderRole, user.id, user.role]);

  useEffect(() => {
    setName(user.name);
    setTitle(user.title);
    setCompany(user.company);
    setEmail(user.email);
    setPhone(user.phone);
    setLocation(user.location);
    setTimezone(user.timezone);
    setDateFormat(user.dateFormat);
    setNotifications(user.notifications);
    setAvatarPreview(user.avatarUrl);
  }, [user]);

  const handleAvatarChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setAvatarPreview(reader.result);
      }
    };
    reader.readAsDataURL(file);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const initials = name
      .split(' ')
      .map((n) => n[0])
      .join('')
      .toUpperCase()
      .slice(0, 2);

    const cleanName = name.trim();
    const cleanCompany = company.trim();
    const parsedCapacity = Number(maxCapacityKg);

    setSavingCapabilities(true);
    try {
      const parsedLocs = splitCsv(serviceLocationsText);
      const payload: Parameters<typeof updateProfileApi>[2] = {
        ...(cleanName.length >= 2 ? { name: cleanName } : {}),
        ...(cleanCompany.length >= 2 ? { company: cleanCompany } : {}),
        title: title.trim(),
        phone: phone.trim(),
        location: location.trim(),
        timezone,
        date_format: dateFormat,
        notification_preferences: { ...notifications },
      };

      if (isProviderRole) {
        payload.services_offered = splitCsv(servicesOfferedText);
        payload.supported_modes = supportedModes;
        payload.operating_regions = parsedLocs;
        payload.service_locations = parsedLocs;
        payload.trade_lanes = splitCsv(tradeLanesText);
        payload.supported_cargo_types = supportedCargoTypes;
        payload.special_handling_capabilities = splitCsv(specialHandlingText);
        if (Number.isFinite(parsedCapacity) && parsedCapacity > 0) {
          payload.max_vehicle_capacity_kg = parsedCapacity;
        }
        payload.is_available = isAvailable;
        payload.availability_note = availabilityNote.trim();
      }

      const res = await updateProfileApi(user.id, user.role, payload);
      if (res.provider) {
        setProviderProfile(res.provider);
      }
      await updateProfile(
        {
          name: cleanName || user.name,
          title: title.trim(),
          company: cleanCompany || user.company,
          email: email.trim(),
          phone: phone.trim(),
          location: location.trim(),
          timezone,
          dateFormat,
          notifications,
          avatarUrl: avatarPreview,
          avatarInitials: initials || user.avatarInitials,
        },
        true
      );
      addToast({
        title: isProviderRole ? 'Profile & provider capabilities saved' : 'Profile & preferences saved',
        description: 'Your updated settings are persisted in PostgreSQL.',
        variant: 'success',
      });
    } catch (err) {
      addToast({
        title: 'Failed to save profile',
        description: err instanceof Error ? err.message : 'Please check your profile fields.',
        variant: 'error',
      });
    } finally {
      setSavingCapabilities(false);
    }
  };

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Account Management"
        title="Profile & Settings"
        description="Manage your personal details, organization profile, active stakeholder role, and operational notification preferences."
        actions={
          <button
            type="button"
            onClick={() => setLogoutConfirmOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-sm border border-[#EBBAB0] bg-[#FDF0ED] px-4 py-2 text-xs font-medium text-[#B42318] hover:bg-[#f9e1dc]"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign Out
          </button>
        }
      />

      <form onSubmit={handleSave} className="space-y-8 max-w-4xl">
        {/* Section 1: User Information & Avatar */}
        <section className="border border-[#DDD8D0] bg-white p-6 space-y-5">
          <div className="border-b border-[#DDD8D0] pb-3">
            <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
              User Information & Profile Picture
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-5">
            {avatarPreview ? (
              <img
                src={avatarPreview}
                alt={name}
                className="h-16 w-16 object-cover border border-[#DDD8D0]"
              />
            ) : (
              <div className="flex h-16 w-16 items-center justify-center bg-[#1A1A1A] font-serif text-xl font-semibold text-[#FAF8F5]">
                {user.avatarInitials}
              </div>
            )}

            <div>
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3.5 py-2 text-xs font-medium text-[#1A1A1A] hover:bg-[#F0EDE7]">
                <Camera className="h-3.5 w-3.5" />
                Upload Profile Photo
                <input
                  type="file"
                  accept="image/*"
                  onChange={handleAvatarChange}
                  className="hidden"
                />
              </label>
              <p className="mt-1.5 text-[11px] text-[#77736D]">
                Visible to invited shipment collaborators in workspace headers.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Full Name
              </label>
              <input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Role Title
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Work Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Contact Phone
              </label>
              <input
                type="text"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        </section>

        {/* Section 2: Company & Stakeholder Role */}
        <section className="border border-[#DDD8D0] bg-white p-6 space-y-5">
          <div className="border-b border-[#DDD8D0] pb-3">
            <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
              Company Details & Stakeholder Role
            </h2>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Organization Name
              </label>
              <input
                type="text"
                value={company}
                onChange={(e) => setCompany(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Office Location
              </label>
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-[#1A1A1A] mb-2">
              Authenticated Stakeholder Role
            </label>
            <div className="inline-flex items-center border border-[#DDD8D0] bg-[#FAF8F5] px-4 py-2.5 text-xs font-medium text-[#1A1A1A]">
              {ROLE_LABELS[user.role]}
            </div>
          </div>
        </section>

        {/* Section 3: Provider Capabilities & Service Coverage */}
        {isProviderRole && (
          <section className="border border-[#DDD8D0] bg-white p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DDD8D0] pb-3">
              <div>
                <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                  Provider Capabilities &amp; Service Coverage
                </h2>
                <p className="text-xs text-[#77736D]">
                  Configure your supported modes, ports, trade lanes, and cargo categories so exporters can discover and match your organization.
                </p>
              </div>
              {providerProfile && providerProfile.profile_complete === false && (
                <span className="inline-flex items-center gap-1.5 rounded-sm border border-[#F3C8B2] bg-[#FDF4ED] px-2.5 py-1 text-[11px] font-medium text-[#9A3412]">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Incomplete Profile ({providerProfile.missing_profile_fields?.join(', ')})
                </span>
              )}
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-medium text-[#1A1A1A]">
                Supported Transport Modes *
              </label>
              <div className="flex flex-wrap gap-3">
                {(['SEA_FREIGHT', 'AIR_FREIGHT'] as ShipmentTransportMode[]).map((mode) => {
                  const checked = supportedModes.includes(mode);
                  return (
                    <label
                      key={mode}
                      className={`inline-flex cursor-pointer items-center gap-2 rounded-sm border px-3 py-2 text-xs ${
                        checked
                          ? 'border-[#D94E28] bg-[#FDF4ED] font-medium text-[#1A1A1A]'
                          : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#57534E]'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setSupportedModes((prev) =>
                            e.target.checked ? [...prev, mode] : prev.filter((m) => m !== mode)
                          )
                        }
                        className="accent-[#D94E28]"
                      />
                      {mode === 'SEA_FREIGHT' ? 'Sea Freight' : 'Air Freight'}
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-medium text-[#1A1A1A]">
                Supported Cargo Categories *
              </label>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 md:grid-cols-3">
                {CARGO_CATEGORY_OPTIONS.map((cat) => {
                  const checked = supportedCargoTypes.includes(cat);
                  return (
                    <label
                      key={cat}
                      className={`flex cursor-pointer items-center gap-2 rounded-sm border px-2.5 py-2 text-xs ${
                        checked
                          ? 'border-[#D94E28] bg-[#FDF4ED] font-medium text-[#1A1A1A]'
                          : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#57534E]'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setSupportedCargoTypes((prev) =>
                            e.target.checked ? [...prev, cat] : prev.filter((c) => c !== cat)
                          )
                        }
                        className="accent-[#D94E28]"
                      />
                      <span>{cat}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Origin &amp; Destination Ports / Cities (comma-separated) *
                </label>
                <input
                  type="text"
                  placeholder="Chennai Port (INMAA), Port of Hamburg (DEHAM), Singapore (SGSIN)"
                  value={serviceLocationsText}
                  onChange={(e) => setServiceLocationsText(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-xs focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Supported Trade Lanes (comma-separated) *
                </label>
                <input
                  type="text"
                  placeholder="Chennai -> Hamburg, Chennai -> Singapore"
                  value={tradeLanesText}
                  onChange={(e) => setTradeLanesText(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-xs focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Logistics Services Offered (comma-separated)
                </label>
                <input
                  type="text"
                  placeholder="Ocean Freight, Air Freight, Customs Coordination, Consolidation"
                  value={servicesOfferedText}
                  onChange={(e) => setServicesOfferedText(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-xs focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Special Handling Capabilities (comma-separated)
                </label>
                <input
                  type="text"
                  placeholder="Temperature monitoring, Phytosanitary inspection, Reefer"
                  value={specialHandlingText}
                  onChange={(e) => setSpecialHandlingText(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-xs focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Max Cargo Weight Capacity (kg)
                </label>
                <input
                  type="number"
                  min={1}
                  placeholder="e.g. 28000"
                  value={maxCapacityKg}
                  onChange={(e) => setMaxCapacityKg(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-xs focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div className="flex flex-col justify-end gap-2">
                <label className="inline-flex items-center gap-2 text-xs font-medium text-[#1A1A1A] cursor-pointer">
                  <input
                    type="checkbox"
                    checked={isAvailable}
                    onChange={(e) => setIsAvailable(e.target.checked)}
                    className="h-4 w-4 accent-[#D94E28]"
                  />
                  Currently Available for New Shipments
                </label>
                <input
                  type="text"
                  placeholder="Availability note (optional)"
                  value={availabilityNote}
                  onChange={(e) => setAvailabilityNote(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-1.5 text-xs focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>
          </section>
        )}

        {/* Section 4: Account Preferences */}
        <section className="border border-[#DDD8D0] bg-white p-6 space-y-5">
          <div className="border-b border-[#DDD8D0] pb-3">
            <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
              Account & Notification Preferences
            </h2>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Operational Timezone
              </label>
              <select
                value={timezone}
                onChange={(e) => setTimezone(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:outline-none"
              >
                <option>Asia/Kolkata (IST)</option>
                <option>Europe/Berlin (CET)</option>
                <option>Europe/Amsterdam (CET)</option>
                <option>Asia/Singapore (SGT)</option>
                <option>UTC</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Date Display Format
              </label>
              <select
                value={dateFormat}
                onChange={(e) =>
                  setDateFormat(e.target.value as 'DD MMM YYYY' | 'YYYY-MM-DD' | 'MM/DD/YYYY')
                }
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:outline-none"
              >
                <option value="DD MMM YYYY">DD MMM YYYY (08 Dec 2026)</option>
                <option value="YYYY-MM-DD">YYYY-MM-DD (2026-12-08)</option>
                <option value="MM/DD/YYYY">MM/DD/YYYY (12/08/2026)</option>
              </select>
            </div>
          </div>

          <div className="divide-y divide-[#DDD8D0] border border-[#DDD8D0] bg-[#FAF8F5]">
            {[
              {
                key: 'documentAlerts' as const,
                label: 'Document validation alerts & missing-field warnings',
              },
              {
                key: 'taskAssignments' as const,
                label: 'New task assignments and due-date reminders',
              },
              {
                key: 'stakeholderInvites' as const,
                label: 'Stakeholder invitation responses',
              },
              {
                key: 'customsUpdates' as const,
                label: 'Customs review and clearance status changes',
              },
              {
                key: 'dailyDigest' as const,
                label: 'Morning shipment ledger summary email',
              },
            ].map((item) => (
              <label
                key={item.key}
                className="flex items-center justify-between px-4 py-3 text-xs text-[#1A1A1A] cursor-pointer"
              >
                <span>{item.label}</span>
                <input
                  type="checkbox"
                  checked={notifications[item.key]}
                  onChange={(e) =>
                    setNotifications((prev) => ({
                      ...prev,
                      [item.key]: e.target.checked,
                    }))
                  }
                  className="h-4 w-4 accent-[#D94E28]"
                />
              </label>
            ))}
          </div>
        </section>

        <div className="flex items-center justify-end gap-3">
          <button
            type="submit"
            disabled={savingCapabilities}
            className="inline-flex items-center gap-2 rounded-sm bg-[#D94E28] px-5 py-2.5 text-sm font-medium text-white hover:bg-[#BD411F] disabled:opacity-60"
          >
            <Save className="h-4 w-4" />
            {savingCapabilities ? 'Saving...' : 'Save Profile & Preferences'}
          </button>
        </div>
      </form>

      {integrationHealth && (
        <section className="border border-[#DDD8D0] bg-white p-6 space-y-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#77736D]">
              External &amp; System Connectivity
            </p>
            <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
              Platform Integration Readiness
            </h2>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {integrationHealth.integrations.map((item) => (
              <div key={item.name} className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-3.5 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-[#1A1A1A]">{item.name}</span>
                  <span
                    className={`rounded-sm px-2 py-0.5 text-[10px] font-medium uppercase ${
                      item.status === 'connected'
                        ? 'bg-[#EBF5EF] text-[#28734D]'
                        : item.status === 'manual_fallback'
                          ? 'bg-[#FEF9EC] text-[#92400E]'
                          : 'bg-[#F0EDE7] text-[#57534E]'
                    }`}
                  >
                    {item.status.replace(/_/g, ' ')}
                  </span>
                </div>
                <p className="text-[#4F4B45]">{item.details}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      <ConfirmationModal
        open={logoutConfirmOpen}
        title="Sign out of LogiConnect?"
        description="You will be returned to the sign-in screen."
        confirmLabel="Sign Out"
        destructive
        onCancel={() => setLogoutConfirmOpen(false)}
        onConfirm={() => {
          setLogoutConfirmOpen(false);
          logout();
          navigate('/login');
        }}
      />
    </div>
  );
};
