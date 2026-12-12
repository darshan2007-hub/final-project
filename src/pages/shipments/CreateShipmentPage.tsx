import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Check, Edit3, Sparkles } from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { PageHeader } from '../../components/common/PageHeader';
import { TransportMode } from '../../types';

interface WizardError {
  message: string;
  step?: number;
  fieldId?: string;
  routeTo?: string;
}

const CATEGORY_DEFAULT_HS: Record<string, string> = {
  'Agricultural & Food Products': '0904.11',
  'Perishable Cargo': '0810.90',
  'Temperature-Controlled Cargo': '0306.17',
  'Dangerous Goods': '2901.10',
  'Fragile Cargo': '7013.49',
  'General Cargo': '3926.90',
  'Industrial Machinery & Components': '8479.89',
  'Pharmaceuticals & Medical Supplies': '3004.90',
  'Textiles & Apparel': '5208.11',
  'Electronics & Energy Systems': '8517.62',
  'Chemicals & Specialty Materials': '2811.22',
};

const KEYWORD_HS_HINTS: Array<[RegExp, string]> = [
  [/turmeric/i, '0910.30'],
  [/cardamom/i, '0908.31'],
  [/pepper|spice/i, '0904.11'],
  [/coffee/i, '0901.11'],
  [/tea/i, '0902.30'],
  [/rice|grain/i, '1006.30'],
  [/cotton|textile|apparel|garment/i, '5208.11'],
  [/pharma|medicine|vaccine|tablet/i, '3004.90'],
  [/machine|pump|valve|motor|turbine/i, '8479.89'],
  [/electronic|solar|battery|chip|sensor/i, '8517.62'],
  [/chemical|acid|resin|polymer/i, '2811.22'],
];

const PORT_LOCATION_HINTS: Array<[RegExp, { city: string; country: string }]> = [
  [/chennai|inmaa|\bmaa\b/i, { city: 'Chennai, Tamil Nadu', country: 'India' }],
  [/kochi|cochin|incok|\bcok\b/i, { city: 'Kochi, Kerala', country: 'India' }],
  [/tuticorin|intut/i, { city: 'Thoothukudi, Tamil Nadu', country: 'India' }],
  [/nhava sheva|jnpt|mumbai|\bbom\b/i, { city: 'Mumbai, Maharashtra', country: 'India' }],
  [/hamburg|deham/i, { city: 'Hamburg', country: 'Germany' }],
  [/frankfurt|\bfra\b/i, { city: 'Frankfurt', country: 'Germany' }],
  [/rotterdam|nlrtm/i, { city: 'Rotterdam', country: 'Netherlands' }],
  [/antwerp|beanr/i, { city: 'Antwerp', country: 'Belgium' }],
  [/dubai|jebel ali|\bdxb\b|aedxb/i, { city: 'Dubai', country: 'UAE' }],
  [/singapore|sgsin|\bsin\b/i, { city: 'Singapore', country: 'Singapore' }],
  [/felixstowe|london|\blhr\b/i, { city: 'London', country: 'UK' }],
  [/los angeles|uslax|\blax\b/i, { city: 'Los Angeles', country: 'USA' }],
];

function addDaysIso(isoDate: string, days: number): string {
  if (!isoDate) return '';
  const dt = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(dt.getTime())) return '';
  dt.setUTCDate(dt.getUTCDate() + days);
  return dt.toISOString().slice(0, 10);
}

function cleanCityFromProfile(rawLoc: string, country: string): string {
  const clean = rawLoc.trim();
  if (!clean) return 'Chennai, Tamil Nadu';
  if (clean.toLowerCase() === country.trim().toLowerCase()) return 'Chennai, Tamil Nadu';
  const suffix = `, ${country.trim()}`.toLowerCase();
  if (clean.toLowerCase().endsWith(suffix)) {
    return clean.slice(0, clean.length - suffix.length).trim() || 'Chennai, Tamil Nadu';
  }
  return clean;
}

function formatPlace(city: string, country: string): string {
  const c = city.trim();
  const cnt = country.trim();
  if (!c) return cnt || '—';
  if (!cnt) return c;
  if (c.toLowerCase().includes(cnt.toLowerCase())) return c;
  return `${c}, ${cnt}`;
}

const STEPS = [
  'Basic Information',
  'Cargo Details',
  'Route Information',
  'Transport Information',
  'Additional Information',
  'Review & Confirm',
];

const SPECIAL_REQ_OPTIONS = [
  'Temperature monitoring',
  'Moisture barrier / Desiccants',
  'Phytosanitary inspection',
  'ISPM-15 certified timber',
  'Dangerous goods / UN label',
  'Shock / Tilt indicator',
];

export const CreateShipmentPage: React.FC = () => {
  const { user, shipments, createEcosystemShipment } = useApp();
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [errors, setErrors] = useState<WizardError[]>([]);
  const [submitting, setSubmitting] = useState(false);

  // Track manual edits so smart auto-fill never overwrites user-customized fields
  const [hsTouched, setHsTouched] = useState(false);
  const [qtyTouched, setQtyTouched] = useState(false);
  const [volTouched, setVolTouched] = useState(false);
  const [destLocTouched, setDestLocTouched] = useState(false);
  const [prefPortsTouched, setPrefPortsTouched] = useState(false);
  const [etdTouched, setEtdTouched] = useState(false);
  const [etaTouched, setEtaTouched] = useState(false);

  // Step 1
  const [name, setName] = useState('');
  const [reference, setReference] = useState(
    `SHP-${new Date().getFullYear()}-${Math.floor(1000 + Math.random() * 8999)}`
  );
  const [cargoDescription, setCargoDescription] = useState('');
  const [cargoCategory, setCargoCategory] = useState('Agricultural & Food Products');
  const [hsCode, setHsCode] = useState('0904.11');

  // Step 2
  const [quantity, setQuantity] = useState('');
  const [packagesCount, setPackagesCount] = useState('1');
  const [weightKg, setWeightKg] = useState('');
  const [lengthCm, setLengthCm] = useState('');
  const [widthCm, setWidthCm] = useState('');
  const [heightCm, setHeightCm] = useState('');
  const [volumeCbm, setVolumeCbm] = useState('');
  const [packagingType, setPackagingType] = useState('20ft Dry Container (FCL)');
  const [specialRequirements, setSpecialRequirements] = useState<string[]>([]);
  const [isDangerousGoods, setIsDangerousGoods] = useState(false);
  const [dgUnNumber, setDgUnNumber] = useState('');

  // Step 3
  const [originCountry, setOriginCountry] = useState('India');
  const [originLocation, setOriginLocation] = useState(
    cleanCityFromProfile(user.location || 'Chennai, Tamil Nadu', 'India')
  );
  const [originPort, setOriginPort] = useState('Chennai Port (INMAA)');
  const [destinationCountry, setDestinationCountry] = useState('Germany');
  const [destinationLocation, setDestinationLocation] = useState('Hamburg');
  const [destinationPort, setDestinationPort] = useState('Port of Hamburg (DEHAM)');
  const [preferredPorts, setPreferredPorts] = useState('Chennai Port (INMAA) -> Port of Hamburg (DEHAM)');
  const [shipperDetails, setShipperDetails] = useState(
    [user.company, user.location].filter(Boolean).join(', ')
  );
  const [consigneeDetails, setConsigneeDetails] = useState('');

  // Step 4
  const [transportMode, setTransportMode] = useState<TransportMode>('Sea Freight');
  const [serviceModeDetail, setServiceModeDetail] = useState<'FCL' | 'LCL'>('FCL');
  const [containerQuantity, setContainerQuantity] = useState('1');
  const [cargoReadyDate, setCargoReadyDate] = useState('');
  const [expectedDeparture, setExpectedDeparture] = useState('');
  const [expectedArrival, setExpectedArrival] = useState('');
  const [incoterms, setIncoterms] = useState('CIF Hamburg');

  const isAirMode = transportMode === 'Air Freight';
  const airVolumetricWeightKg = Number(
    (
      ((Number(lengthCm) || 0) *
        (Number(widthCm) || 0) *
        (Number(heightCm) || 0) *
        (Number(packagesCount) || 1)) /
      6000
    ).toFixed(2)
  );
  const airChargeableWeightKg = Math.max(Number(weightKg) || 0, airVolumetricWeightKg || 0);

  // Auto-fill HS Tariff Code when category or cargo description changes (if user hasn't manually edited HS code)
  useEffect(() => {
    if (hsTouched) return;
    for (const [pattern, code] of KEYWORD_HS_HINTS) {
      if (pattern.test(cargoDescription)) {
        setHsCode(code);
        return;
      }
    }
    const fallbackHs = CATEGORY_DEFAULT_HS[cargoCategory];
    if (fallbackHs) {
      setHsCode(fallbackHs);
    }
  }, [cargoCategory, cargoDescription, hsTouched]);

  // Auto-calculate Volume (CBM) from dimensions or weight (if user hasn't manually edited CBM)
  useEffect(() => {
    if (volTouched) return;
    const l = Number(lengthCm) || 0;
    const w = Number(widthCm) || 0;
    const h = Number(heightCm) || 0;
    const pkgs = Math.max(1, Number(packagesCount) || 1);
    if (l > 0 && w > 0 && h > 0) {
      const cbm = (l * w * h * pkgs) / 1_000_000;
      setVolumeCbm(Math.max(0.1, Number(cbm.toFixed(2))).toString());
    } else if (Number(weightKg) > 0) {
      const estimatedCbm = Math.max(0.5, Number((Number(weightKg) / 450).toFixed(1)));
      setVolumeCbm(estimatedCbm.toString());
    }
  }, [lengthCm, widthCm, heightCm, packagesCount, weightKg, volTouched]);

  // Auto-fill Quantity summary from packagesCount + packagingType when left untouched
  useEffect(() => {
    if (qtyTouched) return;
    const count = Number(packagesCount) || 0;
    if (count > 0 && (isAirMode || packagingType)) {
      setQuantity(`${count} × ${packagingType}`);
    }
  }, [packagesCount, packagingType, isAirMode, qtyTouched]);

  // Auto-update preferred routing & destination location/country from ports when untouched
  useEffect(() => {
    if (!prefPortsTouched && originPort.trim() && destinationPort.trim()) {
      setPreferredPorts(`${originPort.trim()} -> ${destinationPort.trim()}`);
    }
    if (!destLocTouched && destinationPort.trim()) {
      for (const [pattern, hint] of PORT_LOCATION_HINTS) {
        if (pattern.test(destinationPort)) {
          setDestinationLocation(hint.city);
          setDestinationCountry(hint.country);
          break;
        }
      }
    }
  }, [originPort, destinationPort, prefPortsTouched, destLocTouched]);

  // Auto-fill ETD and ETA when Cargo-Ready Date changes (if untouched)
  useEffect(() => {
    if (!cargoReadyDate) return;
    const leadDays = isAirMode ? 1 : 3;
    const transitDays = isAirMode ? 2 : 24;
    if (!etdTouched) {
      const autoEtd = addDaysIso(cargoReadyDate, leadDays);
      setExpectedDeparture(autoEtd);
      if (!etaTouched) {
        setExpectedArrival(addDaysIso(autoEtd, transitDays));
      }
    } else if (!etaTouched && expectedDeparture) {
      setExpectedArrival(addDaysIso(expectedDeparture, transitDays));
    }
  }, [cargoReadyDate, expectedDeparture, isAirMode, etdTouched, etaTouched]);

  const handleModeSwitch = (mode: TransportMode) => {
    setTransportMode(mode);
    if (mode === 'Air Freight') {
      setPackagingType('Active Thermal Air ULD');
      setOriginPort('Chennai International Airport (MAA)');
      setDestinationCountry('UAE');
      setDestinationLocation('Dubai');
      setDestinationPort('Dubai International Air Cargo (DXB)');
      setPreferredPorts('Chennai Airport (MAA) -> Dubai Cargo (DXB)');
      setIncoterms('CIP Dubai Airport');
      setConsigneeDetails((prev) => prev || 'Emirates Botanicals & Diagnostics Trading LLC, Dubai');
    } else {
      setPackagingType('20ft Dry Container (FCL)');
      setOriginPort('Chennai Port (INMAA)');
      setDestinationCountry('Germany');
      setDestinationLocation('Hamburg');
      setDestinationPort('Port of Hamburg (DEHAM)');
      setPreferredPorts('Chennai Port (INMAA) -> Port of Hamburg (DEHAM)');
      setIncoterms('CIF Hamburg');
    }
  };

  const applyPreviousShipmentDefaults = () => {
    const prev = shipments[0];
    if (!prev) return;
    setCargoCategory(prev.cargoCategory || cargoCategory);
    if (prev.hsCode) {
      setHsCode(prev.hsCode);
      setHsTouched(true);
    }
    setOriginCountry(prev.originCountry || originCountry);
    setOriginLocation(cleanCityFromProfile(prev.originLocation || originLocation, prev.originCountry || originCountry));
    setOriginPort(prev.originPort || originPort);
    setDestinationCountry(prev.destinationCountry || destinationCountry);
    setDestinationLocation(cleanCityFromProfile(prev.destinationLocation || destinationLocation, prev.destinationCountry || destinationCountry));
    setDestinationPort(prev.destinationPort || destinationPort);
    setDestLocTouched(true);
    setIncoterms(prev.incoterms || incoterms);
    if (prev.consigneeDetails) setConsigneeDetails(prev.consigneeDetails);
  };

  const applyDemoShipmentDetails = () => {
    const todayIso = new Date().toISOString().slice(0, 10);
    const readyIso = addDaysIso(todayIso, 3);
    const etdIso = addDaysIso(todayIso, 6);
    const etaIso = addDaysIso(todayIso, isAirMode ? 9 : 27);
    const refSuffix = Math.floor(1000 + Math.random() * 8999);

    setErrors([]);
    setHsTouched(true);
    setQtyTouched(true);
    setVolTouched(true);
    setDestLocTouched(true);
    setPrefPortsTouched(true);
    setEtdTouched(true);
    setEtaTouched(true);

    setReference(`SHP-${new Date().getFullYear()}-${refSuffix}`);
    setOriginCountry('India');
    setOriginLocation('Chennai, Tamil Nadu');
    setShipperDetails(
      [user.company || 'Nilgiri Botanicals Exports Pvt Ltd', 'Chennai, Tamil Nadu, India']
        .filter(Boolean)
        .join(', ')
    );

    if (isAirMode) {
      setName('Organic Cardamom Air Consignment — Q4');
      setCargoCategory('Perishable Cargo');
      setHsCode('0908.31');
      setCargoDescription('Export-grade green cardamom pods in vacuum-sealed thermal cartons, palletized for air freight.');
      setPackagesCount('10');
      setQuantity('10 × Active Thermal Air ULD');
      setWeightKg('180');
      setLengthCm('60');
      setWidthCm('240');
      setHeightCm('40');
      setVolumeCbm('5.76');
      setPackagingType('Active Thermal Air ULD');
      setSpecialRequirements(['Temperature monitoring', 'Phytosanitary inspection']);
      setIsDangerousGoods(false);
      setDgUnNumber('');
      setOriginPort('Chennai International Airport (MAA)');
      setDestinationCountry('UAE');
      setDestinationLocation('Dubai');
      setDestinationPort('Dubai International Airport (DXB)');
      setPreferredPorts('Chennai Airport (MAA) -> Dubai Airport (DXB)');
      setConsigneeDetails('Emirates Botanicals & Diagnostics Trading LLC, Al Quoz, Dubai, UAE');
      setIncoterms('CIP Dubai Airport');
    } else {
      setName('Malabar Black Pepper Lot — Hamburg Export');
      setCargoCategory('Agricultural & Food Products');
      setHsCode('0904.11');
      setCargoDescription('Steam-sterilized Malabar black pepper in 25 kg multi-wall kraft bags, palletized and shrink-wrapped.');
      setPackagesCount('160');
      setQuantity('160 × 25 kg Kraft Bags (1 × 20ft FCL)');
      setWeightKg('4000');
      setLengthCm('120');
      setWidthCm('100');
      setHeightCm('140');
      setVolumeCbm('18.5');
      setPackagingType('20ft Dry Container (FCL)');
      setServiceModeDetail('FCL');
      setContainerQuantity('1');
      setSpecialRequirements(['Moisture barrier / Desiccants', 'Phytosanitary inspection', 'ISPM-15 certified timber']);
      setIsDangerousGoods(false);
      setDgUnNumber('');
      setOriginPort('Chennai Port (INMAA)');
      setDestinationCountry('Germany');
      setDestinationLocation('Hamburg');
      setDestinationPort('Port of Hamburg (DEHAM)');
      setPreferredPorts('Chennai Port (INMAA) -> Port of Hamburg (DEHAM)');
      setConsigneeDetails('Rheinland Botanicals GmbH, Speicherstadt 14, 20457 Hamburg, Germany');
      setIncoterms('CIF Hamburg');
    }

    setCargoReadyDate(readyIso);
    setExpectedDeparture(etdIso);
    setExpectedArrival(etaIso);
    setSpecialInstructions('Keep dry and away from strong odors; provide pre-shipment inspection certificate.');
    setNotes('Demo shipment details auto-filled for quick testing.');
    setStep(5);
  };

  // Step 5
  const [specialInstructions, setSpecialInstructions] = useState('');
  const [notes, setNotes] = useState('');

  const toggleRequirement = (req: string) => {
    setSpecialRequirements((prev) =>
      prev.includes(req) ? prev.filter((r) => r !== req) : [...prev, req]
    );
  };

  const collectStepErrors = (targetStep: number): WizardError[] => {
    const errs: WizardError[] = [];
    if (targetStep === 0) {
      if (!name.trim()) errs.push({ message: 'Shipment name is required.', step: 0, fieldId: 'shp-name' });
      if (!reference.trim()) errs.push({ message: 'Shipment reference is required.', step: 0, fieldId: 'shp-ref' });
      if (!cargoDescription.trim()) errs.push({ message: 'Cargo description is required.', step: 0, fieldId: 'shp-cargo-desc' });
    } else if (targetStep === 1) {
      if (!quantity.trim()) errs.push({ message: 'Cargo quantity is required.', step: 1, fieldId: 'shp-qty' });
      if (!weightKg || Number(weightKg) <= 0) errs.push({ message: 'Enter a valid weight in kg.', step: 1, fieldId: 'shp-weight' });
      if (!volumeCbm || Number(volumeCbm) <= 0) errs.push({ message: 'Enter a valid volume in m³.', step: 1, fieldId: 'shp-volume' });
    } else if (targetStep === 2) {
      if (!originCountry.trim() || !originLocation.trim()) {
        errs.push({
          message: 'Origin country and location are required.',
          step: 2,
          fieldId: !originCountry.trim() ? 'shp-origin-country' : 'shp-origin-city',
        });
      }
      if (!destinationCountry.trim() || !destinationLocation.trim()) {
        errs.push({
          message: 'Destination country and location are required.',
          step: 2,
          fieldId: !destinationCountry.trim() ? 'shp-dest-country' : 'shp-dest-city',
        });
      }
      if (!originPort.trim() || !destinationPort.trim()) {
        errs.push({
          message: isAirMode
            ? 'Origin and destination airports are required.'
            : 'Origin and destination seaports are required.',
          step: 2,
          fieldId: !originPort.trim() ? 'shp-origin-port' : 'shp-dest-port',
        });
      }
      if (
        originPort.trim() &&
        destinationPort.trim() &&
        originPort.trim().toLowerCase() === destinationPort.trim().toLowerCase()
      ) {
        errs.push({
          message: 'Origin and destination ports/airports must be different.',
          step: 2,
          fieldId: 'shp-dest-port',
        });
      }
    } else if (targetStep === 3) {
      if (!cargoReadyDate) errs.push({ message: 'Cargo-ready date is required.', step: 3, fieldId: 'shp-cargo-ready' });
      if (!expectedDeparture || !expectedArrival) {
        errs.push({
          message: 'Preferred departure and target arrival dates are required.',
          step: 3,
          fieldId: !expectedDeparture ? 'shp-etd' : 'shp-eta',
        });
      }
      if (expectedDeparture && expectedArrival && expectedArrival < expectedDeparture) {
        errs.push({
          message: 'Target arrival cannot precede departure date.',
          step: 3,
          fieldId: 'shp-eta',
        });
      }
      if (!isAirMode && (!containerQuantity || Number(containerQuantity) < 1)) {
        errs.push({
          message: 'Container quantity must be at least 1.',
          step: 3,
          fieldId: 'shp-container-qty',
        });
      }
    }
    return errs;
  };

  const validateStep = (targetStep: number): boolean => {
    const errs = collectStepErrors(targetStep);
    setErrors(errs);
    return errs.length === 0;
  };

  const jumpToError = (err: WizardError) => {
    if (err.routeTo) {
      navigate(err.routeTo);
      return;
    }
    if (err.step !== undefined) {
      setStep(err.step);
      if (err.fieldId) {
        window.setTimeout(() => {
          const el = document.getElementById(err.fieldId!);
          if (el) {
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
            el.focus();
          }
        }, 70);
      }
    }
  };

  const handleNext = () => {
    if (validateStep(step)) {
      setStep((s) => Math.min(STEPS.length - 1, s + 1));
    }
  };

  const handleConfirm = async () => {
    const allErrs = [0, 1, 2, 3].flatMap((idx) => collectStepErrors(idx));
    if (allErrs.length > 0) {
      setErrors(allErrs);
      jumpToError(allErrs[0]);
      return;
    }
    setErrors([]);
    setSubmitting(true);
    try {
      const created = await createEcosystemShipment({
        reference: reference.trim(),
        name: name.trim(),
        cargoDescription: cargoDescription.trim(),
        cargoCategory,
        quantity: quantity.trim(),
        weightKg: Number(weightKg),
        volumeCbm: Number(volumeCbm),
        packagingType,
        specialRequirements,
        originCountry: originCountry.trim(),
        originLocation: originLocation.trim(),
        originPort: originPort.trim(),
        destinationCountry: destinationCountry.trim(),
        destinationLocation: destinationLocation.trim(),
        destinationPort: destinationPort.trim(),
        preferredPorts: preferredPorts.trim() || `${originPort} -> ${destinationPort}`,
        transportMode,
        expectedDeparture,
        expectedArrival,
        specialInstructions: specialInstructions.trim() || 'Standard export handling.',
        notes: notes.trim(),
        incoterms: incoterms.trim() || 'FOB',
        hsCode: hsCode.trim() || CATEGORY_DEFAULT_HS[cargoCategory] || '0000.00',
        packagesCount: Number(packagesCount) || undefined,
        chargeableWeightKg: isAirMode ? airChargeableWeightKg : undefined,
        dimensionsCm: lengthCm && widthCm && heightCm ? `${lengthCm} x ${widthCm} x ${heightCm} cm` : undefined,
        cargoReadyDate,
        serviceModeDetail: isAirMode ? undefined : serviceModeDetail,
        containerQuantity: isAirMode ? undefined : Number(containerQuantity) || 1,
        preferredVesselDate: isAirMode ? undefined : expectedDeparture,
        preferredFlightDate: isAirMode ? expectedDeparture : undefined,
        shipperDetails: shipperDetails.trim() || undefined,
        consigneeDetails: consigneeDetails.trim() || undefined,
        isDangerousGoods,
        dgUnNumber: isDangerousGoods ? dgUnNumber.trim() : undefined,
      });
      navigate(`/shipments/${created.shipment_id}`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to create shipment.';
      const isAuthErr = /auth|sign in|token|401|expired/i.test(msg);
      const isPortErr = /port|origin|destination/i.test(msg);
      setErrors([
        isAuthErr
          ? { message: `${msg} Click here to sign in and continue.`, routeTo: '/login' }
          : isPortErr
            ? { message: msg, step: 2, fieldId: 'shp-dest-port' }
            : { message: msg, step: 0, fieldId: 'shp-name' },
      ]);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6 pb-24">
      <PageHeader
        eyebrow="New Export Consignment"
        title="Create Shipment"
        description="Register cargo specifications, route preferences, and schedule details to initialize a shared stakeholder workspace."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={applyDemoShipmentDetails}
              className="inline-flex items-center gap-1.5 rounded-sm border border-[#D94E28] bg-[#FDF0ED] px-3.5 py-2 text-xs font-medium text-[#D94E28] hover:bg-[#D94E28] hover:text-white transition-colors"
            >
              <Sparkles className="h-3.5 w-3.5" />
              Fill Demo Details
            </button>
            {shipments.length > 0 && (
              <button
                type="button"
                onClick={applyPreviousShipmentDefaults}
                className="inline-flex items-center gap-1.5 rounded-sm border border-[#DDD8D0] bg-white px-3.5 py-2 text-xs font-medium text-[#1A1A1A] hover:border-[#D94E28]"
              >
                <Sparkles className="h-3.5 w-3.5 text-[#D94E28]" />
                Auto-Fill Corridor from Last Shipment
              </button>
            )}
          </div>
        }
      />

      {/* Horizontal Step Indicator */}
      <div className="overflow-x-auto border border-[#DDD8D0] bg-white">
        <div className="grid min-w-[680px] grid-cols-6 divide-x divide-[#DDD8D0]">
          {STEPS.map((label, idx) => {
            const isActive = idx === step;
            const isCompleted = idx < step;
            return (
              <button
                key={label}
                type="button"
                onClick={() => {
                  if (idx <= step) {
                    setErrors([]);
                    setStep(idx);
                  }
                }}
                className={`flex items-center gap-2.5 px-3.5 py-3 text-left transition-colors ${
                  isActive
                    ? 'bg-[#F0EDE7] border-b-2 border-b-[#D94E28]'
                    : isCompleted
                      ? 'bg-[#FAF8F5] hover:bg-[#F0EDE7]/50'
                      : 'bg-white opacity-60 cursor-default'
                }`}
              >
                <span
                  className={`flex h-5 w-5 shrink-0 items-center justify-center border text-[11px] font-semibold ${
                    isCompleted
                      ? 'border-[#1E5631] bg-[#1E5631] text-white'
                      : isActive
                        ? 'border-[#D94E28] bg-[#D94E28] text-white'
                        : 'border-[#DDD8D0] text-[#77736D]'
                  }`}
                >
                  {isCompleted ? <Check className="h-3 w-3" /> : idx + 1}
                </span>
                <span className="text-xs font-medium text-[#1A1A1A] leading-tight">
                  {label}
                </span>
              </button>
            );
          })}
        </div>
      </div>

      {errors.length > 0 && (
        <div className="border border-[#EBBAB0] bg-[#FDF0ED] px-4 py-3 text-xs text-[#B42318] space-y-1.5">
          {errors.map((err, idx) => (
            <button
              key={`${err.message}-${idx}`}
              type="button"
              onClick={() => jumpToError(err)}
              className="flex w-full items-center justify-between text-left hover:underline"
            >
              <span>• {err.message}</span>
              <span className="ml-3 shrink-0 font-semibold text-[#9A3316]">
                {err.routeTo
                  ? 'Go to Sign In →'
                  : err.step !== undefined
                    ? `Jump to Step ${err.step + 1} →`
                    : ''}
              </span>
            </button>
          ))}
        </div>
      )}

      {/* Step Panels */}
      <div className="border border-[#DDD8D0] bg-white p-6 md:p-8">
        {step === 0 && (
          <div className="space-y-5 max-w-3xl">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                Step 1 — Basic Information &amp; Mode Selection
              </h2>
              <button
                type="button"
                onClick={applyDemoShipmentDetails}
                className="inline-flex items-center gap-1.5 rounded-sm border border-[#D94E28] bg-[#FDF0ED] px-3 py-1.5 text-xs font-medium text-[#D94E28] hover:bg-[#D94E28] hover:text-white transition-colors"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Fill Demo Details
              </button>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {(['Sea Freight', 'Air Freight'] as TransportMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => handleModeSwitch(mode)}
                  className={`rounded-sm border p-3.5 text-left transition-colors ${
                    transportMode === mode
                      ? 'border-[#D94E28] bg-[#FDF4ED]'
                      : 'border-[#DDD8D0] bg-[#FAF8F5] hover:bg-white'
                  }`}
                >
                  <p className="text-xs font-semibold uppercase tracking-wider text-[#1A1A1A]">
                    {mode === 'Sea Freight' ? 'SEA_FREIGHT · Ocean Container' : 'AIR_FREIGHT · Airline Air Cargo'}
                  </p>
                  <p className="mt-1 text-[11px] text-[#77736D]">
                    {mode === 'Sea Freight'
                      ? 'Ports, FCL/LCL containers, Shipping Line bookings & Bill of Lading.'
                      : 'Airports, package dimensions, chargeable weight, ULDs, MAWB/HAWB & flights.'}
                  </p>
                </button>
              ))}
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Shipment Name *
                </label>
                <input
                  id="shp-name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Organic Cardamom Lot — Q4 Dispatch"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Shipment Reference *
                </label>
                <input
                  id="shp-ref"
                  type="text"
                  value={reference}
                  onChange={(e) => setReference(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 font-mono text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Cargo Category
                </label>
                <select
                  value={cargoCategory}
                  onChange={(e) => setCargoCategory(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:outline-none"
                >
                  <option>Agricultural & Food Products</option>
                  <option>Perishable Cargo</option>
                  <option>Temperature-Controlled Cargo</option>
                  <option>Dangerous Goods</option>
                  <option>Fragile Cargo</option>
                  <option>General Cargo</option>
                  <option>Industrial Machinery & Components</option>
                  <option>Pharmaceuticals & Medical Supplies</option>
                  <option>Textiles & Apparel</option>
                  <option>Electronics & Energy Systems</option>
                  <option>Chemicals & Specialty Materials</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  HS Tariff Code {!hsTouched && hsCode ? '(Suggested — confirm against product tariff)' : ''}
                </label>
                <input
                  id="shp-hs"
                  type="text"
                  value={hsCode}
                  onChange={(e) => {
                    setHsTouched(true);
                    setHsCode(e.target.value);
                  }}
                  placeholder="e.g. 0908.31.10"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 font-mono text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
                <p className="mt-1 text-[10px] text-[#77736D]">
                  Suggested from category/keywords — please confirm the authoritative HS code based on your exact product.
                </p>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Cargo Description *
              </label>
              <textarea
                id="shp-cargo-desc"
                rows={3}
                value={cargoDescription}
                onChange={(e) => setCargoDescription(e.target.value)}
                placeholder="Describe goods, commercial grade, inner packaging, and palletization..."
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-5 max-w-3xl">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Step 2 — Cargo Details
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Quantity & Units *
                </label>
                <input
                  id="shp-qty"
                  type="text"
                  value={quantity}
                  onChange={(e) => {
                    setQtyTouched(true);
                    setQuantity(e.target.value);
                  }}
                  placeholder="e.g. 320 Bags (16 Pallets)"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Gross Weight (kg) *
                </label>
                <input
                  id="shp-weight"
                  type="number"
                  min="1"
                  value={weightKg}
                  onChange={(e) => setWeightKg(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm tabular-nums focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Volume (m³) * {!volTouched && volumeCbm ? '(Estimated)' : ''}
                </label>
                <input
                  id="shp-volume"
                  type="number"
                  min="0.1"
                  step="0.1"
                  value={volumeCbm}
                  onChange={(e) => {
                    setVolTouched(true);
                    setVolumeCbm(e.target.value);
                  }}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm tabular-nums focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Packaging / Equipment Type
              </label>
              <select
                value={packagingType}
                onChange={(e) => setPackagingType(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:outline-none"
              >
                {isAirMode ? (
                  <>
                    <option>Active Thermal Air ULD</option>
                    <option>AKE / LD3 Air Cargo Container</option>
                    <option>PMC Air Cargo Pallet</option>
                    <option>IATA Fiberboard & Wooden Crates</option>
                  </>
                ) : (
                  <>
                    <option>20ft Dry Container (FCL)</option>
                    <option>40ft High Cube Container</option>
                    <option>20ft Reefer Container</option>
                    <option>ISPM-15 Certified Timber Crates (LCL)</option>
                    <option>20ft Ventilated Container</option>
                  </>
                )}
              </select>
            </div>

            {isAirMode && (
              <div className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-[#1A1A1A]">
                    Air Cargo Dimensions & Chargeable Weight (6,000 cm³/kg)
                  </p>
                  <span className="text-xs font-semibold text-[#D94E28]">
                    Chargeable: {airChargeableWeightKg.toFixed(1)} kg
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <div>
                    <label className="block text-[11px] font-medium mb-1">Packages *</label>
                    <input
                      type="number"
                      min="1"
                      value={packagesCount}
                      onChange={(e) => setPackagesCount(e.target.value)}
                      className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium mb-1">Length (cm)</label>
                    <input
                      type="number"
                      min="1"
                      value={lengthCm}
                      onChange={(e) => setLengthCm(e.target.value)}
                      className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium mb-1">Width (cm)</label>
                    <input
                      type="number"
                      min="1"
                      value={widthCm}
                      onChange={(e) => setWidthCm(e.target.value)}
                      className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium mb-1">Height (cm)</label>
                    <input
                      type="number"
                      min="1"
                      value={heightCm}
                      onChange={(e) => setHeightCm(e.target.value)}
                      className="w-full rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1.5 text-xs"
                    />
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-4 pt-1 text-xs">
                  <label className="inline-flex items-center gap-2 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={isDangerousGoods}
                      onChange={(e) => setIsDangerousGoods(e.target.checked)}
                      className="accent-[#D94E28]"
                    />
                    <span className="font-medium text-[#1A1A1A]">
                      IATA Dangerous Goods (Requires Shipper&apos;s DGD)
                    </span>
                  </label>
                  {isDangerousGoods && (
                    <input
                      type="text"
                      value={dgUnNumber}
                      onChange={(e) => setDgUnNumber(e.target.value)}
                      placeholder="UN Number (e.g. UN 3373)"
                      className="rounded-sm border border-[#D94E28] bg-white px-2.5 py-1 text-xs"
                    />
                  )}
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-2">
                Special Cargo Requirements
              </label>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {SPECIAL_REQ_OPTIONS.map((req) => {
                  const checked = specialRequirements.includes(req);
                  return (
                    <label
                      key={req}
                      className={`flex items-center gap-2.5 border px-3 py-2 text-xs cursor-pointer transition-colors ${
                        checked
                          ? 'border-[#D94E28] bg-[#FDF4ED] text-[#1A1A1A]'
                          : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#57534E]'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleRequirement(req)}
                        className="accent-[#D94E28]"
                      />
                      {req}
                    </label>
                  );
                })}
              </div>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-5 max-w-3xl">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Step 3 — Route Information
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Origin Country *
                </label>
                <input
                  id="shp-origin-country"
                  type="text"
                  value={originCountry}
                  onChange={(e) => setOriginCountry(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Origin City / Factory Location *
                </label>
                <input
                  id="shp-origin-city"
                  type="text"
                  value={originLocation}
                  onChange={(e) => setOriginLocation(e.target.value)}
                  placeholder="e.g. Kochi, Kerala"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Destination Country *
                </label>
                <input
                  id="shp-dest-country"
                  type="text"
                  value={destinationCountry}
                  onChange={(e) => {
                    setDestLocTouched(true);
                    setDestinationCountry(e.target.value);
                  }}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Destination City / Consignee Hub *
                </label>
                <input
                  id="shp-dest-city"
                  type="text"
                  value={destinationLocation}
                  onChange={(e) => {
                    setDestLocTouched(true);
                    setDestinationLocation(e.target.value);
                  }}
                  placeholder="e.g. Munich Distribution Park"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  {isAirMode ? 'Origin Airport (IATA) *' : 'Origin Sea Port *'}
                </label>
                <input
                  id="shp-origin-port"
                  type="text"
                  value={originPort}
                  onChange={(e) => setOriginPort(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  {isAirMode ? 'Destination Airport (IATA) *' : 'Destination Sea Port *'}
                </label>
                <input
                  id="shp-dest-port"
                  type="text"
                  value={destinationPort}
                  onChange={(e) => setDestinationPort(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Shipper Legal Details
                </label>
                <input
                  type="text"
                  value={shipperDetails}
                  onChange={(e) => setShipperDetails(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Consignee / Receiver Details
                </label>
                <input
                  type="text"
                  value={consigneeDetails}
                  onChange={(e) => setConsigneeDetails(e.target.value)}
                  placeholder="Consignee name & destination facility"
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Preferred Ports / Corridor Notes
              </label>
              <input
                type="text"
                value={preferredPorts}
                onChange={(e) => {
                  setPrefPortsTouched(true);
                  setPreferredPorts(e.target.value);
                }}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-5 max-w-3xl">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Step 4 — Transport Information
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Transport Mode
                </label>
                <select
                  value={transportMode}
                  onChange={(e) => setTransportMode(e.target.value as TransportMode)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:outline-none"
                >
                  <option value="Sea Freight">Sea Freight</option>
                  <option value="Air Freight">Air Freight</option>
                  <option value="Multimodal">Multimodal</option>
                  <option value="Rail Freight">Rail Freight</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Incoterms 2020
                </label>
                <input
                  type="text"
                  value={incoterms}
                  onChange={(e) => setIncoterms(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            {!isAirMode && (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                    Load Mode (FCL / LCL)
                  </label>
                  <select
                    value={serviceModeDetail}
                    onChange={(e) => setServiceModeDetail(e.target.value as 'FCL' | 'LCL')}
                    className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:outline-none"
                  >
                    <option value="FCL">FCL (Full Container Load)</option>
                    <option value="LCL">LCL (Less than Container Load)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                    Container Quantity
                  </label>
                  <input
                    id="shp-container-qty"
                    type="number"
                    min={1}
                    max={50}
                    value={containerQuantity}
                    onChange={(e) => setContainerQuantity(e.target.value)}
                    className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                  />
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  Cargo-Ready Date *
                </label>
                <input
                  id="shp-cargo-ready"
                  type="date"
                  value={cargoReadyDate}
                  onChange={(e) => setCargoReadyDate(e.target.value)}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  {isAirMode ? 'Preferred Flight Departure *' : 'Expected Departure Date *'}
                </label>
                <input
                  id="shp-etd"
                  type="date"
                  value={expectedDeparture}
                  onChange={(e) => {
                    setEtdTouched(true);
                    setExpectedDeparture(e.target.value);
                  }}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                  {isAirMode ? 'Target Airport Arrival *' : 'Expected Arrival Date *'}
                </label>
                <input
                  id="shp-eta"
                  type="date"
                  value={expectedArrival}
                  onChange={(e) => {
                    setEtaTouched(true);
                    setExpectedArrival(e.target.value);
                  }}
                  className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
                />
              </div>
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-5 max-w-3xl">
            <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
              Step 5 — Additional Information
            </h2>
            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Special Handling & Carrier Instructions
              </label>
              <textarea
                rows={3}
                value={specialInstructions}
                onChange={(e) => setSpecialInstructions(e.target.value)}
                placeholder="Stowage requirements, seal verification rules, or dock appointment notes..."
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Internal Shipment Notes
              </label>
              <textarea
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Buyer delivery windows, customs broker reminders, or insurance notes..."
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-sm focus:border-[#1A1A1A] focus:bg-white focus:outline-none"
              />
            </div>
          </div>
        )}

        {step === 5 && (
          <div className="space-y-6">
            <div>
              <h2 className="font-serif text-xl font-semibold text-[#1A1A1A]">
                Step 6 — Review & Confirmation
              </h2>
              <p className="mt-1 text-xs text-[#77736D]">
                Verify all consignment particulars before opening the shared workspace.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {[
                {
                  title: 'Basic Information',
                  editStep: 0,
                  rows: [
                    ['Shipment Name', name],
                    ['Reference', reference],
                    ['Category / HS', `${cargoCategory}${hsCode ? ` (${hsCode})` : ''}`],
                    ['Description', cargoDescription],
                  ],
                },
                {
                  title: 'Cargo Details',
                  editStep: 1,
                  rows: [
                    ['Quantity', quantity],
                    ['Weight / Volume', `${weightKg} kg · ${volumeCbm} m³`],
                    ['Packaging', packagingType],
                    ['Requirements', specialRequirements.join(', ') || 'None'],
                  ],
                },
                {
                  title: 'Route Information',
                  editStep: 2,
                  rows: [
                    ['Origin', formatPlace(originLocation, originCountry)],
                    ['Destination', formatPlace(destinationLocation, destinationCountry)],
                    ['Ports', `${originPort} → ${destinationPort}`],
                    ['Preferred Routing', preferredPorts],
                  ],
                },
                {
                  title: 'Transport & Notes',
                  editStep: 3,
                  rows: [
                    ['Mode & Incoterms', `${transportMode} · ${incoterms}`],
                    ['ETD → ETA', `${expectedDeparture} → ${expectedArrival}`],
                    ['Instructions', specialInstructions || 'Standard export handling'],
                    ['Notes', notes || '—'],
                  ],
                },
              ].map((block) => (
                <div
                  key={block.title}
                  className="border border-[#DDD8D0] bg-[#FAF8F5] p-4 space-y-2.5"
                >
                  <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[#1A1A1A]">
                      {block.title}
                    </h3>
                    <button
                      type="button"
                      onClick={() => setStep(block.editStep)}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[#D94E28] hover:underline"
                    >
                      <Edit3 className="h-3 w-3" />
                      Edit
                    </button>
                  </div>
                  <dl className="space-y-1.5 text-xs">
                    {block.rows.map(([k, v]) => (
                      <div key={k} className="flex justify-between gap-4">
                        <dt className="text-[#77736D] shrink-0">{k}</dt>
                        <dd className="font-medium text-[#1A1A1A] text-right">{v}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Wizard Footer Navigation */}
        <div className="mt-8 flex items-center justify-between border-t border-[#DDD8D0] pt-5">
          <button
            type="button"
            disabled={step === 0}
            onClick={() => {
              setErrors([]);
              setStep((s) => Math.max(0, s - 1));
            }}
            className="inline-flex items-center gap-1.5 rounded-sm border border-[#DDD8D0] bg-white px-4 py-2 text-xs font-medium text-[#1A1A1A] disabled:opacity-40 hover:bg-[#F0EDE7]"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Previous Step
          </button>

          {step < STEPS.length - 1 ? (
            <button
              type="button"
              onClick={handleNext}
              className="inline-flex items-center gap-1.5 rounded-sm bg-[#1A1A1A] px-5 py-2 text-xs font-medium text-white hover:bg-[#333333]"
            >
              Continue
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          ) : (
            <button
              type="button"
              disabled={submitting}
              onClick={handleConfirm}
              className="inline-flex items-center gap-1.5 rounded-sm bg-[#D94E28] px-6 py-2.5 text-xs font-medium text-white hover:bg-[#BD411F] disabled:opacity-50"
            >
              <Check className="h-4 w-4" />
              {submitting ? 'Creating Shipment...' : 'Confirm & Create Shipment'}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
