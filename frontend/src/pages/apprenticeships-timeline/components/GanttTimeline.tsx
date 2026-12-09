import { MouseEvent as ReactMouseEvent, type ReactNode, useState, useRef, useCallback, useMemo, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Bell, CalendarRange, ChevronLeft, ChevronRight, FileSpreadsheet, Hand, Layers3, LocateFixed, LockKeyhole, MoveHorizontal, Users } from 'lucide-react';
import TimelineZoomControls from './TimelineZoomControls';
import MergedTutorDates from './MergedTutorDates';
import DateRangeFilter from './DateRangeFilter';
import { emptyDateRange, matchesDateRange, type DateRangeValue } from './selectFilters';
import { filterTimelineGroups } from '../timelineDateFilter';
import { tutorDisplayName } from '../tutorProfiles';
import type { ProgrammeGroup, Holiday, ZoomLevel, ModuleBlock, CustomModule, CatalogModule, TutorProfile, ModuleLearnerCount, CohortLearnerSummary } from '../types';
import type { ModuleCohortLearnersTarget } from './ModuleCohortLearnersModal';
import type { CohortLearnersTarget } from './CohortLearnersModal';
import { MS, getModuleMeta } from '../data';
import { kbcSwal } from '@/components/feature/sweetAlert';
import {
  generateColumns, getBlockPosition, getTotalWidth,
  formatDate, formatDateShort, startOfWeek,
  buildHolidayAdjustedSessionPlan, rangesOverlap, toLocalIsoDate,
  moduleLearnerCountKey,
} from '../utils';

type SessionPlan = ReturnType<typeof buildHolidayAdjustedSessionPlan>;

// Stable defaults keep memoized layouts and conflict checks intact on hover.
const EMPTY_CUSTOM_MODULES: CustomModule[] = [];
const EMPTY_CATALOG_MODULES: CatalogModule[] = [];
const EMPTY_TUTOR_PROFILES: TutorProfile[] = [];

const holidayDateLabel = (iso: string) => new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', {
  weekday: 'long', day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC',
});

const LEFT_W    = 220;
const TOP_NAV_H = 56;
const ZOOM_BAR_H = 52;
const PROGRAMME_HEADER_H = 76;
const VIRTUAL_ROW_BUFFER_PX = 1400;
const VIRTUAL_VIEWPORT_STEP_PX = 256;
const COHORT_H  = 32;  // thin cohort header strip
const MODULE_H  = 64;  // full-height module row (no overlap)
const MERGED_MODULE_H = 56;
const LANE_H    = MODULE_H;  // keep stacked modules visually consistent with single modules
const NOW_LINE_Z_INDEX = 16;
const NOW_LINE_STYLE = {
  width: 4,
  backgroundImage: 'repeating-linear-gradient(to bottom, #F7A800 0 18px, transparent 18px 27px)',
  borderRadius: 999,
} as const;

// ── Lane / row types ──────────────────────────────────────────────────────
interface LanedBlock {
  blk: ModuleBlock;
  lane: number;
}

interface GanttRow {
  groupName: string;
  lanes: LanedBlock[]; // all blocks with their assigned lane
  laneCount: number;
}

function effectiveBlockEndDate(blk: ModuleBlock, holidays: Holiday[] = []): string {
  return buildHolidayAdjustedSessionPlan(blk, holidays).effectiveEndDate || blk.endDate;
}

function nextIsoDate(dateStr: string): string {
  const date = new Date(`${dateStr}T00:00:00`);
  date.setDate(date.getDate() + 1);
  return toLocalIsoDate(date);
}

function shiftIsoDate(dateStr: string, days: number): string {
  const [year, month, day] = dateStr.split('-').map(Number);
  const date = new Date(year || 1970, (month || 1) - 1, day || 1);
  date.setDate(date.getDate() + days);
  return toLocalIsoDate(date);
}

function inclusiveDaysBetween(startDate: string, endDate: string): number {
  const start = new Date(`${startDate}T00:00:00`);
  const end = new Date(`${endDate}T00:00:00`);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return 1;
  return Math.max(1, Math.round((end.getTime() - start.getTime()) / 86400000) + 1);
}

// One row per distinct groupName.
// Sequential modules share a lane; overlapping modules each get a free lane.
function buildGanttRows(blks: ModuleBlock[], holidays: Holiday[] = [], groupNames: string[] = []): GanttRow[] {
  const rowMap = new Map<string, GanttRow>();
  const order: string[] = [];
  const blocksByGroup = new Map<string, ModuleBlock[]>();
  const endDates = new Map<ModuleBlock, string>();
  const endDate = (blk: ModuleBlock) => {
    if (!endDates.has(blk)) endDates.set(blk, effectiveBlockEndDate(blk, holidays));
    return endDates.get(blk)!;
  };

  for (const name of groupNames) {
    if (rowMap.has(name)) continue;
    rowMap.set(name, { groupName: name, lanes: [], laneCount: 1 });
    order.push(name);
  }

  for (const blk of blks) {
    const key = (blk.groupName || '').trim();
    if (!rowMap.has(key)) {
      rowMap.set(key, { groupName: key, lanes: [], laneCount: 1 });
      order.push(key);
    }
    blocksByGroup.set(key, [...(blocksByGroup.get(key) || []), blk]);
  }

  for (const key of order) {
    const row = rowMap.get(key)!;
    const sortedGroupBlocks = [...(blocksByGroup.get(key) || [])].sort((a, b) => a.startDate.localeCompare(b.startDate));

    for (const blk of sortedGroupBlocks) {

      let lane = 0;
      while (row.lanes.some(item => item.lane === lane
        && item.blk.startDate <= endDate(blk) && blk.startDate <= endDate(item.blk))) lane += 1;
      row.lanes.push({ blk, lane });
      row.laneCount = Math.max(row.laneCount, lane + 1);
    }
  }

  return order.map(k => rowMap.get(k)!);
}

function rowHeight(row: GanttRow): number {
  return row.laneCount * LANE_H;
}

function getDateCenter(pos: { left: number; width: number }): number {
  return pos.left + Math.max(1, pos.width) / 2;
}

function clampMarkerCenter(left: number, width: number, radius = 8): number {
  if (width <= radius * 2) return width / 2;
  return Math.min(width - radius, Math.max(radius, left));
}

// Extract group label from cohort label, e.g. "Cohort 1 - G1" → "G1"
function extractGroup(label: string): string {
  const m = label.match(/[-–]\s*([A-Za-z0-9]+)\s*$/);
  return m ? m[1] : '';
}

function getBlockDisplayName(blk: ModuleBlock, customModules: CustomModule[]) {
  return resolveModuleMeta(blk.mod as string, customModules).lbl;
}

// Some LMS titles contain the tutor's name as a prefix or suffix. Keep source
// titles intact and omit that duplicate name only on merged module cards.
function getMergedCardLabel(name: string, tutor: string) {
  const aliases = tutor.split(/[,;/&]/).flatMap(person => {
    const full = person.trim().replace(/\s+/g, ' ');
    const untitled = full.replace(/^(?:dr|prof|professor|mr|mrs|ms)\.?\s+/i, '');
    return [full, untitled, untitled.split(' ')[0]];
  }).filter(Boolean).sort((a, b) => b.length - a.length);
  for (const alias of aliases) for (const separator of [' - ', '-', ' – ', '–', ' — ', '—', ': ', ':']) {
    const label = name.trim();
    const prefix = `${alias}${separator}`;
    const suffix = `${separator}${alias}`;
    if (label.toLowerCase().startsWith(prefix.toLowerCase()) && label.length > prefix.length) return label.slice(prefix.length).trim();
    if (label.toLowerCase().endsWith(suffix.toLowerCase()) && label.length > suffix.length) return label.slice(0, -suffix.length).trim();
  }
  return name;
}

function parseLocalDateTime(isoDate: string, time24: string): Date {
  const [year, month, day] = isoDate.split('-').map(Number);
  const [hourRaw = '0', minuteRaw = '0'] = time24.split(':');
  const hour = Number(hourRaw);
  const minute = Number(minuteRaw);
  return new Date(year || 1970, (month || 1) - 1, day || 1, Number.isNaN(hour) ? 0 : hour, Number.isNaN(minute) ? 0 : minute, 0, 0);
}

function hasSessionEnded(date: string, endTime: string, now: Date): boolean {
  return parseLocalDateTime(date, endTime) <= now;
}

function parseLocalDateOnly(isoDate: string): Date | null {
  const [year, month, day] = isoDate.split('-').map(Number);
  if (!year || !month || !day) return null;
  const date = new Date(year, month - 1, day);
  return Number.isNaN(date.getTime()) ? null : date;
}

function getModuleExpiryWarning(endDate: string, now = new Date()): { daysRemaining: number; label: string; title: string } | null {
  const end = parseLocalDateOnly(endDate);
  if (!end) return null;
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const daysRemaining = Math.ceil((end.getTime() - today.getTime()) / 86400000);
  if (daysRemaining < 0 || daysRemaining > 14) return null;
  const label = daysRemaining === 0
    ? 'Ends today'
    : daysRemaining === 1
    ? 'Ends tomorrow'
    : `Ends in ${daysRemaining} days`;
  return {
    daysRemaining,
    label,
    title: `${label}. Take action before ${formatDate(endDate)}.`,
  };
}

function buildSessionPlanCacheKey(blk: ModuleBlock, activeHolidays: Holiday[] = []): string {
  const holidayKey = [...activeHolidays]
    .sort((a, b) => a.id.localeCompare(b.id))
    .map(holiday => `${holiday.id}:${holiday.startDate}:${holiday.endDate}`)
    .join(',');
  return [
    blk.id,
    blk.startDate,
    blk.endDate,
    blk.sessions,
    [...(blk.days || [])].sort().join(','),
    holidayKey,
  ].join('|');
}

function timeToMinutes(time24: string): number | null {
  const [hRaw, mRaw] = time24.split(':');
  const h = Number(hRaw);
  const m = Number(mRaw);
  if (Number.isNaN(h) || Number.isNaN(m)) return null;
  return h * 60 + m;
}

function timeRangesOverlap(aStart: string, aEnd: string, bStart: string, bEnd: string): boolean {
  const as = timeToMinutes(aStart);
  const ae = timeToMinutes(aEnd);
  const bs = timeToMinutes(bStart);
  const be = timeToMinutes(bEnd);
  if (as === null || ae === null || bs === null || be === null) return false;
  return as < be && ae > bs;
}

function forEachOverlappingTutorSessionPair<T extends { date: string; tutor: string; startTime: string; endTime: string }>(
  sessions: T[],
  onPair: (a: T, b: T) => void,
): void {
  const grouped = new Map<string, T[]>();
  sessions.forEach(session => {
    const key = `${session.date}|${session.tutor}`;
    const group = grouped.get(key);
    if (group) group.push(session);
    else grouped.set(key, [session]);
  });

  grouped.forEach(group => {
    if (group.length < 2) return;
    for (let i = 0; i < group.length; i += 1) {
      for (let j = i + 1; j < group.length; j += 1) {
        const a = group[i];
        const b = group[j];
        if (!timeRangesOverlap(a.startTime, a.endTime, b.startTime, b.endTime)) continue;
        onPair(a, b);
      }
    }
  });
}

function splitPeople(value: string): string[] {
  return value
    .split(/\s*(?:\+|&|,|;)\s*/g)
    .map(item => item.trim())
    .filter(Boolean);
}

const TUTOR_CONFLICT_GOLDEN_ANGLE = 137.508;

function hslToHex(hue: number, saturation: number, lightness: number): string {
  const s = saturation / 100;
  const l = lightness / 100;
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const x = c * (1 - Math.abs(((hue / 60) % 2) - 1));
  const m = l - c / 2;
  let r = 0;
  let g = 0;
  let b = 0;

  if (hue < 60) {
    r = c; g = x;
  } else if (hue < 120) {
    r = x; g = c;
  } else if (hue < 180) {
    g = c; b = x;
  } else if (hue < 240) {
    g = x; b = c;
  } else if (hue < 300) {
    r = x; b = c;
  } else {
    r = c; b = x;
  }

  return [r, g, b]
    .map(channel => Math.round((channel + m) * 255).toString(16).padStart(2, '0'))
    .join('')
    .toUpperCase()
    .padStart(6, '0')
    .replace(/^/, '#');
}

function tutorConflictColorAt(index: number): string {
  const hue = (index * TUTOR_CONFLICT_GOLDEN_ANGLE + 12) % 360;
  const saturation = 72 + (index % 3) * 7;
  const lightness = 38 + (index % 2) * 8;
  return hslToHex(hue, saturation, lightness);
}

function tutorConflictColor(key: string): string {
  let hash = 0;
  for (let index = 0; index < key.length; index += 1) {
    hash = (hash * 31 + key.charCodeAt(index)) >>> 0;
  }
  return tutorConflictColorAt(hash);
}

function normalizeModuleLookup(value: string): string {
  return value.trim().toLowerCase().replace(/[^a-z0-9]+/g, '');
}

function moduleLookupVariants(value: string): string[] {
  const raw = String(value || '').trim();
  const withoutSessionSuffix = raw.replace(/\b\d+\s*s(?:essions?)?\b/gi, '').trim();
  const normalized = [raw, withoutSessionSuffix].map(normalizeModuleLookup).filter(Boolean);
  if (normalized.includes('social') || normalized.includes('socialmedia')) {
    normalized.push('social', 'socialmedia');
  }
  return Array.from(new Set(normalized));
}

function resolveCatalogModuleForBlock(blk: ModuleBlock, customModules: CustomModule[], catalogModules: CatalogModule[]): CatalogModule | undefined {
  const rawValue = String(blk.mod || '');
  const displayValue = getBlockDisplayName(blk, customModules);
  const lookupVariants = new Set([...moduleLookupVariants(rawValue), ...moduleLookupVariants(displayValue)]);
  return catalogModules.find(module => {
    const normalizedName = normalizeModuleLookup(module.name);
    return String(module.id) === rawValue || lookupVariants.has(normalizedName);
  });
}

function getCurrentSessionSummary(
  blk: ModuleBlock,
  customModules: CustomModule[],
  catalogModules: CatalogModule[],
  activeHolidays: Holiday[] = [],
  holidayPlan?: SessionPlan,
) {
  const plannedTotal = blk.source === 'LMS' ? 0 : Math.max(1, blk.sessions || 1);
  const now = new Date();
  const endTime = blk.sessionEndTime || '11:00';
  const plan = holidayPlan || buildHolidayAdjustedSessionPlan(blk, activeHolidays);
  const sessionDates = plan.sessions.length ? plan.sessions : [{ date: blk.startDate, originalNumber: 1, isClash: false, isExtension: false, holidays: [], countedNumber: 1 }];
  const affected = plan.originalClashedSessions;
  const total = plannedTotal;
  const completed = Math.min(total, sessionDates.filter(session => hasSessionEnded(session.date, endTime, now)).length);
  const isFinished = total > 0 && completed >= total;
  const nextIndex = sessionDates.findIndex(session => !hasSessionEnded(session.date, endTime, now));
  const index = total > 0 ? (nextIndex >= 0 ? nextIndex : Math.min(completed, total - 1)) : 0;
  const selectedSession = sessionDates[index] || sessionDates[0];
  const number = total > 0 ? Math.min(total, Math.max(1, index + 1)) : 0;
  const catalogModule = resolveCatalogModuleForBlock(blk, customModules, catalogModules);
  const savedName = selectedSession ? catalogModule?.sessionNames?.[selectedSession.originalNumber - 1]?.trim() || '' : '';

  return {
    number,
    total,
    plannedTotal,
    completed,
    isFinished,
    affected,
    extensionAffected: plan.extensionClashedSessions,
    allAffected: plan.clashedSessions,
    scheduledDates: plan.sessions.length,
    validCountedSessions: plan.countedSessions,
    effectiveEndDate: plan.effectiveEndDate,
    originalEndDate: plan.originalEndDate,
    baselineEndDate: plan.baselineEndDate,
    extensionDays: plan.extensionDays,
    date: selectedSession?.date || blk.startDate,
    name: savedName,
    hasRealName: Boolean(savedName),
  };
}

function coverageTutorName(profileId: string, tutorProfiles: TutorProfile[]): string {
  return tutorProfiles.find(profile => profile.id === profileId)?.name || 'Selected cover';
}

function getBlockCoverageItems(blk: ModuleBlock, tutorProfiles: TutorProfile[], activeHolidays: Holiday[] = [], holidayPlan?: SessionPlan) {
  const plan = holidayPlan || buildHolidayAdjustedSessionPlan(blk, activeHolidays);
  const sessionDateByNumber = new Map<number, string>();
  plan.sessions.forEach(session => {
    sessionDateByNumber.set(session.originalNumber, session.date);
  });

  return (blk.sessionCoverage || [])
    .filter(item => item.tutorUnavailable)
    .map(item => ({
      sessionNumber: item.sessionNumber,
      date: sessionDateByNumber.get(item.sessionNumber) || blk.startDate,
      assignedTutor: blk.tutor || 'Primary tutor',
      coverageTutor: item.coverageTutorProfileId ? coverageTutorName(item.coverageTutorProfileId, tutorProfiles) : '',
      reason: item.tutorUnavailableReason || item.coverageReason || '',
      isCovered: Boolean(item.coverageTutorProfileId),
    }))
    .sort((a, b) => a.sessionNumber - b.sessionNumber);
}

interface LeftLabelEntry {
  key: string;
  label: string;
  meta: string;
  color: string;
  top: number;
  height: number;
}

function buildLeftLabelEntries(ganttRows: GanttRow[], customModules: CustomModule[]): LeftLabelEntry[] {
  const entries: LeftLabelEntry[] = [];
  let offsetY = 0;

  ganttRows.forEach((row, idx) => {
    const rh = rowHeight(row);
    const firstBlk = row.lanes[0]?.blk;
    const label = row.groupName || (firstBlk ? getBlockDisplayName(firstBlk, customModules) : '');
    const color = firstBlk ? resolveBlockMeta(firstBlk, customModules).bg : '#4A6DB0';
    entries.push({ key: `row-${idx}`, label, meta: firstBlk ? '' : 'No matching LMS dates', color, top: offsetY, height: rh });
    offsetY += rh;
  });

  return entries;
}

function resolveModuleMeta(mod: string, customModules: CustomModule[]) {
  if (mod in MS) return getModuleMeta(mod);
  const cm = customModules.find(c => c.id === mod || c.name === mod);
  if (cm) return { lbl: cm.name, bg: cm.bg, tx: cm.tx };
  return getModuleMeta(mod);
}

function contrastColor(hex: string): string {
  const h = hex.replace('#', '');
  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);
  return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.55 ? '#1F2937' : '#ffffff';
}

function resolveBlockMeta(blk: ModuleBlock, customModules: CustomModule[]) {
  const baseMeta = resolveModuleMeta(blk.mod as string, customModules);
  if (!blk.color) {
    return baseMeta;
  }
  return {
    ...baseMeta,
    bg: blk.color,
    tx: contrastColor(blk.color),
  };
}

interface TooltipData {
  referenceSource?: 'LMS';
  blk: ModuleBlock;
  cohortLabel: string;
  cohortColor: string;
  programmeName: string;
  programmeColor: string;
  holidays: Holiday[];
  holidayPlan?: SessionPlan;
  x: number;
  y: number;
  customModules: CustomModule[];
  tutorProfiles: TutorProfile[];
}

interface ClashMarker {
  date: string;
  type: 'Holiday clash' | 'Tutor conflict' | 'Replacement clash';
  modules: string[];
  cohorts: string[];
  groups: string[];
  explanation: string;
  count?: number;
  endDate?: string;
}

interface TimelineTutorConflictPair {
  key: string;
  date: string;
  tutor: string;
  blockIds: [string, string];
  labels: [string, string];
  entries: TutorConflictEntry[];
}

interface TimelineTutorConnector {
  key: string;
  x: number;
  top: number;
  bottom: number;
  labels: string[];
  date: string;
  tutor: string;
  color: string;
  points: { y: number; entry: TutorConflictEntry }[];
  entries: TutorConflictEntry[];
}

type BadgeTooltipData = {
  type: 'tutor' | 'holiday' | 'coverage';
  title: string;
  tone: {
    header: string;
    border: string;
    text: string;
  };
  summary: string;
  rows: string[];
  x: number;
  y: number;
};

type ExtensionTooltipData = {
  moduleName: string;
  expectedEndDate: string;
  actualEndDate: string;
  extensionWeeks: number;
  affectedSessions: number;
  reasons: string[];
  x: number;
  y: number;
};

type TutorConflictTooltipData = {
  labels: string[];
  entries: TutorConflictEntry[];
  activeIndex: number;
  tutor: string;
  date: string;
  color: string;
  x: number;
  y: number;
};

type TutorConflictEntry = {
  moduleName: string;
  moduleColor: string;
  programmeName: string;
  cohortName: string;
  className: string;
  startTime: string;
  endTime: string;
  position: 'upper' | 'lower' | 'same row';
};

function moduleTintStyle(color: string): { background: string; color: string; borderColor: string } {
  return {
    background: `${color}24`,
    color,
    borderColor: `${color}55`,
  };
}

interface ExpiringModuleSummary {
  key: string;
  groupIdx: number;
  rowIdx: number;
  blockId: string;
  moduleName: string;
  programmeName: string;
  cohortName: string;
  className: string;
  startDate: string;
  endDate: string;
  targetDate: string;
  color: string;
  warning: {
    daysRemaining: number;
    label: string;
    title: string;
  };
}

interface ClassSummary {
  key: string;
  groupIdx: number;
  rowIdx: number;
  className: string;
  programmeName: string;
  cohortName: string;
  moduleCount: number;
  color: string;
  dateRange: string;
  targetDate: string;
  firstClashDate: string;
  clashCount: number;
  holidayClashCount: number;
  tutorConflictCount: number;
  replacementClashCount: number;
  expiryWarningCount: number;
  moduleBreakdown: {
    label: string;
    blockId: string;
    dateRange: string;
    targetDate: string;
    clashCount: number;
    isFinished: boolean;
    expiryWarning?: { daysRemaining: number; label: string; title: string };
    holidayClashCount: number;
    tutorConflictCount: number;
    replacementClashCount: number;
  }[];
}

interface Props {
  groups: ProgrammeGroup[];
  /** Learners selected for each module vs the cohort's learner total, keyed by moduleLearnerCountKey. */
  moduleLearnerCounts?: Map<string, ModuleLearnerCount>;
  /** Opens the cohort learner list for a module (from its learner count chip). */
  onViewModuleLearners?: (target: ModuleCohortLearnersTarget) => void;
  /** Learner-directory members per cohort id, for programme and cohort learner totals. */
  cohortLearners?: Map<string, CohortLearnerSummary>;
  /** Opens the learner list for a programme's cohorts, or for one cohort. */
  onViewCohortLearners?: (target: CohortLearnersTarget) => void;
  holidays: Holiday[];
  customModules?: CustomModule[];
  catalogModules?: CatalogModule[];
  tutorProfiles?: TutorProfile[];
  zoom: ZoomLevel;
  onZoomChange: (z: ZoomLevel) => void;
  showZoomControls?: boolean;
  toolbarControls?: ReactNode;
  beforeTimeline?: ReactNode;
  onManageHolidays?: () => void;
  onAddRow: (groupIdx: number) => void;
  onEditRow: (groupIdx: number, rowIdx: number, blockId?: string, returnToChoice?: boolean) => void;
  onEditCatalogModule?: (moduleId: number) => void;
  onViewMonthlyBreakdown?: (groupIdx: number, rowIdx: number, blockId: string) => void;
  onDeleteRow: (groupIdx: number, rowIdx: number) => void | Promise<void>;
  onEditProgram?: (groupId: string) => void;
  onDeleteProgram?: (groupId: string) => void;
  onCloneProgram?: (groupId: string) => void;
  onCloneRow?: (groupIdx: number, rowIdx: number) => void;
  onCloneGroup?: (groupIdx: number, rowIdx: number, groupName: string) => void;
  onCloneModule?: (groupIdx: number, rowIdx: number, blockId: string) => void;
  onMoveModuleDates?: (groupIdx: number, rowIdx: number, blockId: string, nextStartDate: string, nextEndDate: string) => boolean | Promise<boolean>;
  onReorderRow?: (fromGroupIdx: number, fromRowIdx: number, toGroupIdx: number, toRowIdx: number, position?: 'before' | 'after') => void;
  onReorderGroup?: (fromGroupIdx: number, toGroupIdx: number) => void;
  onExportExcel?: () => void;
  exportExcelDisabled?: boolean;
  canManageCohorts?: boolean;
  canAddCohorts?: boolean;
  canDeleteCohorts?: boolean;
  referenceSource?: 'LMS';
  mergedSources?: boolean;
}

// ── View window per zoom level ────────────────────────────────────────────
function getMaxModuleEndDate(groups: ProgrammeGroup[], holidays: Holiday[] = []): Date | null {
  let max: Date | null = null;
  for (const grp of groups) {
    for (const row of grp.rows) {
      const selectedHolidayIds = new Set(row.holidayIds || []);
      const rowHolidays = selectedHolidayIds.size
        ? holidays.filter(holiday => selectedHolidayIds.has(holiday.id))
        : [];
      for (const blk of row.blks) {
        const endDate = effectiveBlockEndDate(blk, rowHolidays);
        if (!endDate) continue;
        const d = new Date(endDate);
        if (!Number.isNaN(d.getTime()) && (max === null || d > max)) max = d;
      }
    }
  }
  return max;
}

function getDefaultViewWindow(zoom: ZoomLevel, groups?: ProgrammeGroup[], holidays: Holiday[] = [], fitModules = false): { start: Date; end: Date } {
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  if (zoom === 'week') return getNormalizedWeekWindow(now);
  if (zoom === 'day') return { start: shiftDateByDays(now, -14), end: shiftDateByDays(now, 28) };
  const currentYearEnd = new Date(now.getFullYear(), 11, 31);

  // Compute end from last module end date, padded to end of that year
  const maxEnd = groups ? getMaxModuleEndDate(groups, holidays) : null;
  const dynamicEnd = maxEnd
    ? new Date(maxEnd.getFullYear(), 11, 31)   // Dec 31 of last module's year
    : null;

  if (fitModules && groups?.length) {
    const starts = groups.flatMap(group => group.rows.flatMap(row => row.blks.map(block => block.startDate))).sort();
    const first = starts[0] ? parseLocalDateOnly(starts[0]) : null;
    if (first && dynamicEnd) return {
      start: new Date(Math.min(first.getFullYear(), now.getFullYear()), 0, 1),
      end: dynamicEnd > currentYearEnd ? dynamicEnd : currentYearEnd,
    };
  }

  const end = dynamicEnd ?? new Date(2027, zoom === 'year' ? 11 : 6, 31);
  return { start: new Date(Math.min(2025, now.getFullYear()), 0, 1), end: end > currentYearEnd ? end : currentYearEnd };
}

function getNormalizedWeekWindow(anchor: Date): { start: Date; end: Date } {
  const start = startOfWeek(anchor);
  start.setHours(0, 0, 0, 0);
  const end = new Date(start);
  end.setDate(start.getDate() + 6);
  end.setHours(0, 0, 0, 0);
  return { start, end };
}

function shiftDateByDays(date: Date, days: number): Date {
  const next = new Date(date);
  next.setDate(next.getDate() + days);
  return next;
}

// ── Tooltip ───────────────────────────────────────────────────────────────
function daysBetweenIsoDates(a: string, b: string): number {
  const start = new Date(a);
  const end = new Date(b);
  if (Number.isNaN(start.getTime()) || Number.isNaN(end.getTime())) return Number.POSITIVE_INFINITY;
  return Math.round((end.getTime() - start.getTime()) / 86400000);
}

function groupClashMarkers(markers: ClashMarker[], maxGapDays = 14): ClashMarker[] {
  const grouped: ClashMarker[] = [];
  [...markers].sort((a, b) => a.date.localeCompare(b.date)).forEach(marker => {
    const last = grouped[grouped.length - 1];
    if (!last || last.type !== marker.type || daysBetweenIsoDates(last.endDate || last.date, marker.date) > maxGapDays) {
      grouped.push({ ...marker, count: marker.count || 1, endDate: marker.endDate || marker.date });
      return;
    }
    last.endDate = marker.endDate || marker.date;
    last.count = (last.count || 1) + (marker.count || 1);
    last.modules = Array.from(new Set([...last.modules, ...marker.modules]));
    last.cohorts = Array.from(new Set([...last.cohorts, ...marker.cohorts]));
    last.groups = Array.from(new Set([...last.groups, ...marker.groups]));
    last.explanation = `${last.count} ${last.type.toLowerCase()} markers grouped from ${formatDateShort(last.date)} to ${formatDateShort(last.endDate)}.`;
  });
  return grouped;
}

function getClashTone(type: ClashMarker['type']) {
  if (type === 'Tutor conflict') {
    return {
      label: 'Tutor Conflict',
      line: '#7C3AED',
      bg: 'rgba(124,58,237,0.12)',
      shadow: 'rgba(124,58,237,0.28)',
      header: '#7C3AED',
      border: '#DDD6FE',
      text: '#6D28D9',
    };
  }
  if (type === 'Replacement clash') {
    return {
      label: 'Replacement Clash',
      line: '#EA580C',
      bg: 'rgba(234,88,12,0.12)',
      shadow: 'rgba(234,88,12,0.28)',
      header: '#EA580C',
      border: '#FED7AA',
      text: '#C2410C',
    };
  }
  return {
    label: 'Holiday Clash',
    line: '#DC2626',
    bg: 'rgba(220,38,38,0.10)',
    shadow: 'rgba(220,38,38,0.30)',
    header: '#DC2626',
    border: '#FECACA',
    text: '#B91C1C',
  };
}

function ModuleTooltip({ data, currentDate, onClose }: { data: TooltipData; currentDate: Date; onClose: () => void }) {
  const mod = resolveBlockMeta(data.blk, data.customModules);
  const displayName = getBlockDisplayName(data.blk, data.customModules);
  const hasHolidays = data.holidays.length > 0;
  const sessionSummary = getCurrentSessionSummary(data.blk, data.customModules, [], data.holidays, data.holidayPlan);
  const displayEndDate = sessionSummary.effectiveEndDate || data.blk.endDate;
  const expiryWarning = sessionSummary.isFinished ? null : getModuleExpiryWarning(displayEndDate, currentDate);
  const hasHolidayClashes = sessionSummary.allAffected > 0;
  const holidayWeeksLabel = `${sessionSummary.allAffected} week${sessionSummary.allAffected !== 1 ? 's' : ''}`;
  const scheduleDayLabel = data.blk.days?.length ? data.blk.days.join('/') : 'scheduled';
  const extensionLabel = sessionSummary.extensionDays > 0
    ? `${Math.max(1, Math.round(sessionSummary.extensionDays / 7))} week${Math.max(1, Math.round(sessionSummary.extensionDays / 7)) !== 1 ? 's' : ''}`
    : '';
  const holidayPlan = data.holidayPlan || buildHolidayAdjustedSessionPlan(data.blk, data.holidays);
  const deliveryWeeks = holidayPlan.sessions.length + holidayPlan.skippedSessions.length;
  const shiftedToByDate = new Map<string, string>();
  holidayPlan.sessions.forEach(session => {
    if (session.shiftedFrom) shiftedToByDate.set(session.shiftedFrom.date, session.date);
  });
  const holidayDetails = data.holidays.map(holiday => ({
    holiday,
    skippedSessions: holidayPlan.skippedSessions.filter(session =>
      session.holidays.some(item => item.id === holiday.id)
    ),
  }));
  const showLegacyHolidayOverlap = false;

  return (
    <div className="fixed z-50 pointer-events-none"
      style={{ left: Math.max(12, Math.min(data.x + 12, window.innerWidth - 400)), top: Math.max(data.y - 10, 8) }}>
      <div className="bg-white rounded-xl border border-gray-200 shadow-lg w-96 max-w-[calc(100vw-24px)] max-h-[calc(100vh-24px)] overflow-hidden pointer-events-auto">
        <div className="px-4 py-3 flex items-center gap-2" style={{ background: mod.bg }}>
          <span className="font-extrabold text-sm flex-1 truncate" style={{ color: mod.tx }}>{displayName}</span>
          <button onClick={onClose} className="w-5 h-5 flex items-center justify-center rounded-full opacity-60 hover:opacity-100 cursor-pointer transition-opacity" style={{ color: mod.tx }}>
            <i className="ri-close-line text-xs" />
          </button>
        </div>
        <div className="max-h-[calc(100vh-78px)] overflow-y-auto px-4 py-3 space-y-2.5">
          <div className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full shrink-0" style={{ background: data.programmeColor }} />
            <span className="text-xs font-semibold text-gray-700">{data.programmeName.replace('\n', ' ')}</span>
            <span className="ml-auto text-xs font-bold px-2 py-0.5 rounded-full" style={{ background: `${data.cohortColor}18`, color: data.cohortColor }}>
              {data.cohortLabel}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-5 h-5 flex items-center justify-center shrink-0">
              <i className="ri-user-line text-gray-400 text-xs" />
            </div>
            <div>
              <p className="text-xs text-gray-400 leading-none">Tutor / Lecturer</p>
              <p className="text-xs font-bold text-gray-800 mt-0.5">{data.blk.tutor || (data.referenceSource ? 'Not assigned in LMS' : '—')}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-5 h-5 flex items-center justify-center shrink-0">
              <i className="ri-user-star-line text-gray-400 text-xs" />
            </div>
            <div>
              <p className="text-xs text-gray-400 leading-none">Coach Name</p>
              <p className="text-xs font-bold text-gray-800 mt-0.5">{data.blk.coachName || 'â€”'}</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <div className="w-5 h-5 flex items-center justify-center shrink-0">
              <i className="ri-calendar-line text-gray-400 text-xs" />
            </div>
            <div>
              <p className="text-xs text-gray-400 leading-none">Dates</p>
              <p className="text-xs font-bold text-gray-800 mt-0.5">
                {data.referenceSource ? data.blk.startDate : formatDate(data.blk.startDate)} &rarr; {data.referenceSource ? displayEndDate : formatDate(displayEndDate)}
              </p>
              {data.referenceSource && data.blk.startDateSource === 'created_at' && <p className="mt-1 text-xs font-semibold text-amber-800">From created_at (start_date missing)</p>}
              {data.referenceSource && data.blk.endDateSource === 'weeks' && <p className="mt-1 text-xs font-semibold text-amber-800">End estimated from {data.blk.lmsWeeks} week{data.blk.lmsWeeks === 1 ? '' : 's'} (end_date missing)</p>}
              {data.referenceSource && (data.blk.lmsHolidayDelayWeeks ?? 0) > 0 && <p className="mt-1 text-xs text-violet-700">
                Original LMS dates: {data.blk.lmsOriginalStartDate} → {data.blk.lmsOriginalEndDate}.
                {' '}Holiday delay: {data.blk.lmsHolidayDelayWeeks} week{data.blk.lmsHolidayDelayWeeks === 1 ? '' : 's'}.
              </p>}
              <p className="text-xs text-gray-400">
                {data.referenceSource ? `Source: LMS · Module ID: ${data.blk.moduleCatalogueId}` : <>{deliveryWeeks} weeks{sessionSummary.extensionDays > 0 ? ' including holiday weeks' : ''}</>}
              </p>
            </div>
          </div>
          {(data.blk.days?.length || data.blk.sessionStartTime) && (
            <div className="flex items-center gap-2">
              <div className="w-5 h-5 flex items-center justify-center shrink-0">
                <i className="ri-time-line text-gray-400 text-xs" />
              </div>
              <div>
                <p className="text-xs text-gray-400 leading-none">Schedule</p>
                {data.blk.days?.length ? (
                  <p className="text-xs font-bold text-gray-800 mt-0.5 capitalize">
                    {data.blk.days.map(d => d.charAt(0).toUpperCase() + d.slice(1)).join(', ')}
                  </p>
                ) : null}
                {data.blk.sessionStartTime && (
                  <p className="text-xs text-gray-500">
                    {data.blk.sessionStartTime}{data.blk.sessionEndTime ? ` – ${data.blk.sessionEndTime}` : ''}
                  </p>
                )}
              </div>
            </div>
          )}
          {expiryWarning && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-950">
              <div className="flex items-start gap-2">
                <i className="ri-alert-line mt-0.5 text-sm text-amber-700" />
                <div className="min-w-0">
                  <p className="font-extrabold text-amber-950">Module ending soon</p>
                  <p className="mt-0.5 font-semibold text-amber-800">
                    {expiryWarning.label}. Take action before {formatDate(displayEndDate)}.
                  </p>
                </div>
              </div>
            </div>
          )}
          {(hasHolidays || hasHolidayClashes) && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-950">
              <div className="grid grid-cols-2 gap-2">
                <div className="rounded bg-white/80 px-2 py-1.5">
                  <p className="text-[10px] font-bold uppercase tracking-wide text-amber-700">Module sessions</p>
                  <p className="mt-0.5 text-sm font-extrabold text-amber-950">{sessionSummary.plannedTotal}</p>
                </div>
                <div className="rounded bg-white/80 px-2 py-1.5">
                  <p className="text-[10px] font-bold uppercase tracking-wide text-amber-700">Holiday weeks</p>
                  <p className="mt-0.5 text-sm font-extrabold text-amber-950">{holidayWeeksLabel}</p>
                </div>
              </div>
              {data.holidays.length > 0 && (
                <div className="mt-2 space-y-1.5">
                  {holidayDetails.map(({ holiday, skippedSessions }) => (
                    <div key={holiday.id} className="overflow-hidden rounded-md border border-amber-100 bg-white/90">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0 px-2 py-1.5">
                          <p className="truncate text-[11px] font-extrabold text-amber-950">{holiday.label}</p>
                          {holiday.type && (
                            <p className="mt-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-700">{holiday.type}</p>
                          )}
                        </div>
                        <p className="shrink-0 rounded-bl-md bg-amber-100 px-2 py-1 text-right text-[10px] font-extrabold text-amber-800">
                          {formatDateShort(holiday.startDate)} - {formatDateShort(holiday.endDate)}
                        </p>
                      </div>
                      {skippedSessions.length > 0 && (
                        <div className="border-t border-amber-100 bg-amber-50/70 px-2 py-1.5">
                          <p className="text-[10px] font-extrabold uppercase tracking-wide text-amber-700">
                            Affected sessions
                          </p>
                          <div className="mt-1 space-y-1">
                            {skippedSessions.map(session => {
                              const shiftedTo = shiftedToByDate.get(session.date);
                              return (
                                <div
                                  key={`${holiday.id}-${session.date}-${session.originalNumber}`}
                                  className="flex items-center justify-between gap-2 rounded border border-amber-100 bg-white px-2 py-1 text-[10.5px] font-bold text-amber-950"
                                >
                                  <span className="shrink-0 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-extrabold text-amber-800">
                                    Session {session.originalNumber}
                                  </span>
                                  <span className="min-w-0 truncate text-right text-amber-900">
                                    {formatDateShort(session.date)}{shiftedTo ? ` -> ${formatDateShort(shiftedTo)}` : ''}
                                  </span>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
          {showLegacyHolidayOverlap && hasHolidays && (
            <div className="rounded-lg p-2.5 border" style={{ background: '#FFF8E0', borderColor: '#F7A800' }}>
              <div className="flex items-center gap-1.5 mb-1.5">
                <i className="ri-alert-line text-xs" style={{ color: '#C49A00' }} />
                <span className="text-xs font-bold" style={{ color: '#C49A00' }}>Holiday Overlap</span>
              </div>
              {data.holidays.map(h => (
                <p key={h.id} className="text-xs text-gray-600">
                  {h.label} ({formatDateShort(h.startDate)}–{formatDateShort(h.endDate)})
                </p>
              ))}
              {sessionSummary.affected > 0 && (
                <p className="mt-1.5 border-t border-amber-200 pt-1.5 text-xs font-semibold text-red-600">
                  {sessionSummary.affected} session{sessionSummary.affected !== 1 ? 's' : ''} clashed with the holiday range{sessionSummary.affected !== 1 ? 's' : ''}.
                </p>
              )}
              {sessionSummary.extensionAffected > 0 && (
                <p className="mt-1 text-xs font-semibold text-red-600">
                  {sessionSummary.extensionAffected} replacement session{sessionSummary.extensionAffected !== 1 ? 's' : ''} also clashed during the extension.
                </p>
              )}
              {sessionSummary.extensionDays > 0 && (
                <p className="mt-1 text-xs font-semibold text-amber-800">
                  The no-holiday {sessionSummary.plannedTotal}-session schedule would have ended on {formatDate(sessionSummary.baselineEndDate)}. Because {sessionSummary.allAffected} {scheduleDayLabel} session{sessionSummary.allAffected !== 1 ? 's' : ''} clashed with holidays, the timeline was extended{extensionLabel ? ` by around ${extensionLabel}` : ''} to {formatDate(displayEndDate)} to preserve the required {sessionSummary.plannedTotal} counted session{sessionSummary.plannedTotal !== 1 ? 's' : ''}.
                </p>
              )}
            </div>
          )}
          {data.blk.notes && (
            <p className="text-xs text-gray-500 italic border-t border-gray-100 pt-2">{data.blk.notes}</p>
          )}
        </div>
      </div>
    </div>
  );
}

function ClashTooltip({ marker, x, y }: { marker: ClashMarker; x: number; y: number }) {
  const isGrouped = (marker.count || 1) > 1 || Boolean(marker.endDate && marker.endDate !== marker.date);
  const tone = getClashTone(marker.type);
  return (
    <div
      className="fixed pointer-events-none z-50"
      style={{ left: Math.min(x + 12, window.innerWidth - 320), top: Math.max(y - 8, 8), pointerEvents: 'none' }}
    >
      <div
        className="w-80 max-w-[calc(100vw-24px)] overflow-hidden rounded-xl border bg-white shadow-lg"
        style={{ borderColor: tone.border, pointerEvents: 'none' }}
      >
        <div className="flex items-center gap-2 px-3 py-2 text-white" style={{ background: tone.header }}>
          <i className="ri-alert-line text-sm" />
          <span className="truncate text-sm font-extrabold">
            {isGrouped ? `${marker.count || 1} ${tone.label}s` : tone.label} {isGrouped ? `${formatDateShort(marker.date)} to ${formatDateShort(marker.endDate || marker.date)}` : `on ${formatDateShort(marker.date)}`}
          </span>
        </div>
        <div className="space-y-2 px-3 py-2 text-xs">
          <p className="font-extrabold" style={{ color: tone.text }}>{tone.label}</p>
          <p className="font-semibold text-gray-700">{marker.explanation}</p>
          {marker.modules.length > 0 && <p className="text-gray-500"><strong>Modules:</strong> {marker.modules.join(', ')}</p>}
          {marker.cohorts.length > 0 && <p className="text-gray-500"><strong>Cohorts:</strong> {marker.cohorts.join(', ')}</p>}
          {marker.groups.length > 0 && <p className="text-gray-500"><strong>Groups:</strong> {marker.groups.join(', ')}</p>}
        </div>
      </div>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────
function BadgeTooltip({ data }: { data: BadgeTooltipData }) {
  return (
    <div
      className="fixed pointer-events-none z-50"
      style={{ left: Math.min(data.x + 12, window.innerWidth - 340), top: Math.max(data.y - 8, 8) }}
    >
      <div className="w-80 max-w-[calc(100vw-24px)] overflow-hidden rounded-xl border bg-white shadow-lg" style={{ borderColor: data.tone.border }}>
        <div className="flex items-center gap-2 px-3 py-2 text-white" style={{ background: data.tone.header }}>
          <i className={`${data.type === 'coverage' ? 'ri-shield-user-line' : 'ri-alert-line'} text-sm`} />
          <span className="truncate text-sm font-extrabold">{data.title}</span>
        </div>
        <div className="space-y-2 px-3 py-2 text-xs">
          <p className="font-semibold text-gray-700">{data.summary}</p>
          {data.rows.length > 0 && (
            <div className="space-y-1">
              {data.rows.map((row, index) => (
                <p key={`${data.type}-${index}`} className="rounded-md bg-slate-50 px-2 py-1 font-semibold text-gray-600">
                  {row}
                </p>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function ExtensionTooltip({ data }: { data: ExtensionTooltipData }) {
  return (
    <div
      className="fixed pointer-events-none z-50"
      style={{ left: Math.min(data.x + 12, window.innerWidth - 360), top: Math.max(data.y - 8, 8) }}
    >
      <div className="w-[340px] max-w-[calc(100vw-24px)] overflow-hidden rounded-xl border border-amber-300 bg-white shadow-lg">
        <div className="flex items-center gap-2 bg-amber-500 px-3 py-2 text-white">
          <i className="ri-time-line text-sm" />
          <span className="truncate text-sm font-extrabold">Timeline extension</span>
        </div>
        <div className="space-y-2 px-3 py-2 text-xs">
          <p className="font-extrabold text-gray-900">{data.moduleName}</p>
          <p className="font-semibold text-gray-700">
            Expected end was <strong>{formatDate(data.expectedEndDate)}</strong>, but {data.affectedSessions} affected session{data.affectedSessions !== 1 ? 's' : ''} needed replacement, so the module was extended by {data.extensionWeeks} week{data.extensionWeeks !== 1 ? 's' : ''}.
          </p>
          {data.reasons.length > 0 && (
            <div className="space-y-1">
              {data.reasons.map(reason => (
                <p key={reason} className="rounded-md bg-amber-50 px-2 py-1 font-semibold text-amber-900">
                  {reason}
                </p>
              ))}
            </div>
          )}
          <p className="rounded-md bg-emerald-50 px-2 py-1 font-extrabold text-emerald-800">
            Actual end: {formatDate(data.actualEndDate)}
          </p>
        </div>
      </div>
    </div>
  );
}

function TutorConflictTooltip({ data }: { data: TutorConflictTooltipData }) {
  const active = data.entries[data.activeIndex];
  const otherEntries = data.entries.filter((_, index) => index !== data.activeIndex);
  const directionText = otherEntries
    .map(entry => {
      if (!active) return `${entry.moduleName} is also booked at this time.`;
      if (entry.position === active.position) return `${entry.moduleName} is on the same row.`;
      return `${entry.moduleName} is ${entry.position === 'upper' ? 'above' : 'below'} this marker.`;
    })
    .join(' ');

  return (
    <div
      className="fixed pointer-events-none z-50"
      style={{ left: Math.min(data.x + 12, window.innerWidth - 390), top: Math.max(data.y - 8, 8) }}
    >
      <div className="w-[370px] max-w-[calc(100vw-24px)] overflow-hidden rounded-xl border bg-white shadow-lg" style={{ borderColor: data.color }}>
        <div className="flex items-center gap-2 px-3 py-2 text-white" style={{ background: data.color }}>
          <div className="flex min-w-0 items-center gap-2">
            <i className="ri-user-shared-line text-sm" />
            <span className="truncate text-sm font-extrabold">Tutor conflict</span>
          </div>
        </div>
        <div className="space-y-2 px-3 py-2 text-xs">
          <div className="grid grid-cols-2 gap-2">
            <p className="rounded-md bg-slate-50 px-2 py-1 font-semibold text-gray-600">
              Tutor: <span className="font-extrabold text-gray-900">{data.tutor || 'Unassigned'}</span>
            </p>
            <p className="rounded-md bg-slate-50 px-2 py-1 font-semibold text-gray-600">
              Date: <span className="font-extrabold text-gray-900">{formatDateShort(data.date)}</span>
            </p>
          </div>
          <p className="rounded-md px-2 py-1.5 font-extrabold" style={{ background: `${data.color}14`, color: data.color }}>
            {directionText || 'This tutor is booked on more than one session at the same time.'}
          </p>
          <div className="space-y-1">
            {data.entries.map((entry, index) => (
              <div
                key={`${entry.programmeName}-${entry.cohortName}-${entry.moduleName}-${index}`}
                className="rounded-md px-2 py-1.5"
                style={{ background: index === data.activeIndex ? `${entry.moduleColor}22` : `${entry.moduleColor}10` }}
              >
                <div className="flex items-center gap-2">
                  <span className="min-w-0 flex-1 truncate font-extrabold text-gray-900">{entry.moduleName}</span>
                  <span className="shrink-0 rounded border px-1.5 py-px font-extrabold" style={moduleTintStyle(entry.moduleColor)}>
                    {entry.position}
                  </span>
                </div>
                <p className="mt-1 truncate font-semibold text-gray-700">
                  {entry.programmeName} / {entry.cohortName}
                </p>
                <p className="truncate font-semibold text-gray-500">
                  Class: {entry.className || 'Unassigned'} / Time: {entry.startTime} - {entry.endTime}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function GanttTimeline(props: Props) {
  const [dates, setDates] = useState(emptyDateRange);
  const groups = useMemo(() => filterTimelineGroups(props.groups, props.holidays, dates, props.referenceSource),
    [props.groups, props.holidays, dates, props.referenceSource]);
  // Display positions change when rows are filtered. All mutations must still
  // address the original programme/cohort, including those hidden by the filter.
  const originalGroupIndex = (gi: number) => props.groups.findIndex(group => group.id === groups[gi]?.id);
  const originalRowIndex = (gi: number, ri: number) => props.groups[originalGroupIndex(gi)]?.rows.findIndex(row => row.id === groups[gi]?.rows[ri]?.id) ?? -1;
  const originalRow = (gi: number, ri: number): [number, number] => [originalGroupIndex(gi), originalRowIndex(gi, ri)];
  return <TimelineCanvas {...props} groups={groups} dates={dates} onDatesChange={setDates}
    dateResultCounts={{ shown: groups.reduce((sum, group) => sum + group.rows.reduce((count, row) => count + row.blks.length, 0), 0),
      total: props.groups.reduce((sum, group) => sum + group.rows.reduce((count, row) => count + row.blks.length, 0), 0) }}
    beforeTimeline={<>{props.beforeTimeline}{(dates.from || dates.to) && !groups.length && <p role="status" className="px-4 py-8 text-center text-sm text-gray-500">No modules match the selected dates.</p>}</>}
    onAddRow={gi => props.onAddRow(originalGroupIndex(gi))}
    onEditRow={(gi, ri, ...args) => props.onEditRow(...originalRow(gi, ri), ...args)}
    onDeleteRow={(gi, ri) => props.onDeleteRow(...originalRow(gi, ri))}
    onViewMonthlyBreakdown={props.onViewMonthlyBreakdown && ((gi, ri, blockId) => props.onViewMonthlyBreakdown!(...originalRow(gi, ri), blockId))}
    onCloneRow={props.onCloneRow && ((gi, ri) => props.onCloneRow!(...originalRow(gi, ri)))}
    onCloneGroup={props.onCloneGroup && ((gi, ri, name) => props.onCloneGroup!(...originalRow(gi, ri), name))}
    onCloneModule={props.onCloneModule && ((gi, ri, blockId) => props.onCloneModule!(...originalRow(gi, ri), blockId))}
    onMoveModuleDates={props.onMoveModuleDates && ((gi, ri, ...args) => props.onMoveModuleDates!(...originalRow(gi, ri), ...args))}
    onReorderRow={props.onReorderRow && ((fromGi, fromRi, toGi, toRi, position) => props.onReorderRow!(...originalRow(fromGi, fromRi), ...originalRow(toGi, toRi), position))}
    onReorderGroup={props.onReorderGroup && ((fromGi, toGi) => props.onReorderGroup!(originalGroupIndex(fromGi), originalGroupIndex(toGi)))} />;
}

function TimelineCanvas({
  groups, holidays, customModules = EMPTY_CUSTOM_MODULES, catalogModules = EMPTY_CATALOG_MODULES, tutorProfiles = EMPTY_TUTOR_PROFILES, moduleLearnerCounts, onViewModuleLearners, cohortLearners, onViewCohortLearners, zoom, onZoomChange,
  onManageHolidays, onAddRow, onEditRow, onDeleteRow, onEditProgram, onDeleteProgram,
  onCloneProgram, onCloneRow, onCloneGroup, onCloneModule,
  onEditCatalogModule, onViewMonthlyBreakdown, onMoveModuleDates, onReorderRow, onReorderGroup, onExportExcel, exportExcelDisabled = false, canManageCohorts: allowManagement = true, canAddCohorts: allowAdding = allowManagement, canDeleteCohorts: allowDeleting = allowManagement,
  referenceSource, mergedSources = false, showZoomControls = true, toolbarControls, beforeTimeline,
  dates, onDatesChange: setDates, dateResultCounts,
}: Props & { dates: DateRangeValue; onDatesChange: (value: DateRangeValue) => void; dateResultCounts: { shown: number; total: number } }) {
  const canManageCohorts = allowManagement && !referenceSource && !mergedSources;
  const canAddCohorts = allowAdding && !referenceSource && !mergedSources;
  const canDeleteCohorts = allowDeleting && !referenceSource && !mergedSources;
  const canManageAny = canManageCohorts || canAddCohorts || canDeleteCohorts;
  const [moduleMovementEnabled, setModuleMovementEnabled] = useState(false);
  const canMoveModuleDates = canManageCohorts && moduleMovementEnabled && Boolean(onMoveModuleDates);
  const fitModules = Boolean(referenceSource) || mergedSources;
  const dateFilterLabel = referenceSource ? 'LMS timeline' : mergedSources ? 'Merged timeline' : 'Programme timeline';
  const cohortHeaderHeight = COHORT_H;
  const [tooltip, setTooltip]             = useState<TooltipData | null>(null);
  const [holidayTip, setHolidayTip]       = useState<{ h: Holiday; x: number; y: number } | null>(null);
  const [clashTip, setClashTip] = useState<{ marker: ClashMarker; x: number; y: number } | null>(null);
  const [badgeTip, setBadgeTip] = useState<BadgeTooltipData | null>(null);
  const [extensionTip, setExtensionTip] = useState<ExtensionTooltipData | null>(null);
  const [tutorConflictTip, setTutorConflictTip] = useState<TutorConflictTooltipData | null>(null);
  const [classesOpen, setClassesOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [classSearch, setClassSearch] = useState('');
  const [showCompletedClasses, setShowCompletedClasses] = useState(false);
  const [collapsedClassProgrammes, setCollapsedClassProgrammes] = useState<Set<string>>(new Set());
  const [lastClassSelection, setLastClassSelection] = useState<{ classKey: string; moduleKey?: string } | null>(null);
  const [classesPopupPosition, setClassesPopupPosition] = useState({ left: 12, top: 12, width: 360, maxHeight: 520 });
  const [notificationsPopupPosition, setNotificationsPopupPosition] = useState({ left: 12, top: 12, width: 380, maxHeight: 520 });
  const [focusedTimelineTarget, setFocusedTimelineTarget] = useState<{ groupIdx?: number; rowKey?: string; blockId?: string } | null>(null);
  const [pendingTimelineNavigation, setPendingTimelineNavigation] = useState<{ groupIdx?: number; rowKey?: string; targetDate: string; centerDate?: boolean } | null>(null);
  const [moduleDateDrag, setModuleDateDrag] = useState<{
    groupIdx: number;
    rowIdx: number;
    blockId: string;
    startX: number;
    deltaDays: number;
    originalStartDate: string;
    originalEndDate: string;
  } | null>(null);
  const [editChoice, setEditChoice] = useState<{
    blk: ModuleBlock;
    moduleLabel: string;
    programmeName: string;
    cohortLabel: string;
    groupIdx: number;
    rowIdx: number;
    catalogModule?: CatalogModule;
  } | null>(null);
  const [viewWindow, setViewWindow] = useState(() => getDefaultViewWindow(zoom, groups, holidays, fitModules));
  const [collapsedGroups, setCollapsedGroups] = useState<Set<string>>(() => new Set());
  const [crossRowTutorConnectors, setCrossRowTutorConnectors] = useState<TimelineTutorConnector[]>([]);
  const [viewportWidth, setViewportWidth] = useState(() => (typeof window === 'undefined' ? 1280 : window.innerWidth));
  const [virtualViewport, setVirtualViewport] = useState(() => ({ top: 0, bottom: typeof window === 'undefined' ? 900 : window.innerHeight }));
  const [fixedScrollbarBounds, setFixedScrollbarBounds] = useState({ left: 0, width: 0, visible: false });
  const [todayKey, setTodayKey] = useState(() => toLocalIsoDate(new Date()));
  const currentDate = useMemo(() => parseLocalDateOnly(todayKey) || new Date(), [todayKey]);
  const ganttContainerRef = useRef<HTMLDivElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const fixedScrollbarRef = useRef<HTMLDivElement>(null);
  const headerTrackRef = useRef<HTMLDivElement>(null);
  const headerScrollFrame = useRef<number | null>(null);
  const fixedScrollbarSyncing = useRef(false);
  const fixedScrollbarSyncedLeft = useRef<number | null>(null);
  const panState = useRef<{ pointerId: number; x: number; y: number; scrollLeft: number; scrollTop: number; localScroll: boolean; windowY: number } | null>(null);
  const timelineSurfaceRef = useRef<HTMLDivElement>(null);
  const classesButtonRef = useRef<HTMLButtonElement>(null);
  const classesPopupRef = useRef<HTMLDivElement>(null);
  const notificationsButtonRef = useRef<HTMLButtonElement>(null);
  const notificationsPopupRef = useRef<HTMLDivElement>(null);
  const floatingTipMoveFrame = useRef<number | null>(null);
  const pendingFloatingTipMove = useRef<{ type: 'tooltip' | 'badge' | 'extension' | 'holiday' | 'tutorConflict'; x: number; y: number } | null>(null);
  const virtualViewportFrame = useRef<number | null>(null);
  const suppressModuleClickRef = useRef(false);
  const sourceLabelW = viewportWidth < 640 ? (mergedSources ? 140 : 184) : viewportWidth < 1024 ? 210 : LEFT_W;
  const leftW = sourceLabelW;

  const scheduleFloatingTipMove = useCallback((type: 'tooltip' | 'badge' | 'extension' | 'holiday' | 'tutorConflict', x: number, y: number) => {
    if (typeof window === 'undefined') return;
    pendingFloatingTipMove.current = { type, x, y };
    if (floatingTipMoveFrame.current !== null) return;
    floatingTipMoveFrame.current = window.requestAnimationFrame(() => {
      const move = pendingFloatingTipMove.current;
      floatingTipMoveFrame.current = null;
      pendingFloatingTipMove.current = null;
      if (!move) return;
      if (move.type === 'tooltip') setTooltip(prev => prev ? { ...prev, x: move.x, y: move.y } : null);
      else if (move.type === 'badge') setBadgeTip(prev => prev ? { ...prev, x: move.x, y: move.y } : null);
      else if (move.type === 'extension') setExtensionTip(prev => prev ? { ...prev, x: move.x, y: move.y } : null);
      else if (move.type === 'holiday') setHolidayTip(prev => prev ? { ...prev, x: move.x, y: move.y } : null);
      else setTutorConflictTip(prev => prev ? { ...prev, x: move.x, y: move.y } : null);
    });
  }, []);

  const updateClassesPopupPosition = useCallback(() => {
    if (typeof window === 'undefined') return;
    const button = classesButtonRef.current;
    if (!button) return;
    const rect = button.getBoundingClientRect();
    const width = Math.min(360, Math.max(280, window.innerWidth - 24));
    const belowTop = rect.bottom + 8;
    const preferredMaxHeight = 520;
    const belowSpace = window.innerHeight - belowTop - 12;
    const aboveSpace = rect.top - 12;
    const shouldOpenAbove = belowSpace < 260 && aboveSpace > belowSpace;
    const maxHeight = Math.max(240, Math.min(preferredMaxHeight, shouldOpenAbove ? aboveSpace - 8 : belowSpace));
    const top = shouldOpenAbove ? Math.max(12, rect.top - maxHeight - 8) : belowTop;
    const left = Math.min(
      Math.max(12, rect.right - width),
      Math.max(12, window.innerWidth - width - 12),
    );
    setClassesPopupPosition({ left, top, width, maxHeight });
  }, []);

  const updateNotificationsPopupPosition = useCallback(() => {
    if (typeof window === 'undefined') return;
    const button = notificationsButtonRef.current;
    if (!button) return;
    const rect = button.getBoundingClientRect();
    const width = Math.min(380, Math.max(292, window.innerWidth - 24));
    const belowTop = rect.bottom + 8;
    const preferredMaxHeight = 520;
    const belowSpace = window.innerHeight - belowTop - 12;
    const aboveSpace = rect.top - 12;
    const shouldOpenAbove = belowSpace < 260 && aboveSpace > belowSpace;
    const maxHeight = Math.max(240, Math.min(preferredMaxHeight, shouldOpenAbove ? aboveSpace - 8 : belowSpace));
    const top = shouldOpenAbove ? Math.max(12, rect.top - maxHeight - 8) : belowTop;
    const left = Math.min(
      Math.max(12, rect.right - width),
      Math.max(12, window.innerWidth - width - 12),
    );
    setNotificationsPopupPosition({ left, top, width, maxHeight });
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const handleResize = () => setViewportWidth(window.innerWidth);
    handleResize();
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;

    let midnightTimer: number | undefined;
    const syncToday = () => {
      const nextKey = toLocalIsoDate(new Date());
      setTodayKey(previous => previous === nextKey ? previous : nextKey);
    };
    const scheduleNextMidnight = () => {
      const now = new Date();
      const nextMidnight = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, 0, 0, 5);
      midnightTimer = window.setTimeout(() => {
        syncToday();
        scheduleNextMidnight();
      }, Math.max(1000, nextMidnight.getTime() - now.getTime()));
    };

    syncToday();
    scheduleNextMidnight();
    const pollTimer = window.setInterval(syncToday, 60000);
    return () => {
      if (midnightTimer !== undefined) window.clearTimeout(midnightTimer);
      window.clearInterval(pollTimer);
    };
  }, []);

  useEffect(() => () => {
    if (headerScrollFrame.current !== null) {
      window.cancelAnimationFrame(headerScrollFrame.current);
      headerScrollFrame.current = null;
    }
    if (floatingTipMoveFrame.current !== null) {
      window.cancelAnimationFrame(floatingTipMoveFrame.current);
      floatingTipMoveFrame.current = null;
    }
    if (virtualViewportFrame.current !== null) {
      window.cancelAnimationFrame(virtualViewportFrame.current);
      // Allow effects to schedule again after React's development cleanup.
      virtualViewportFrame.current = null;
    }
  }, []);

  const updateVirtualViewport = useCallback(() => {
    if (typeof window === 'undefined') return;
    if (virtualViewportFrame.current !== null) return;
    virtualViewportFrame.current = window.requestAnimationFrame(() => {
      virtualViewportFrame.current = null;
      const surface = timelineSurfaceRef.current;
      if (!surface || !surface.getClientRects().length) return;
      const rect = surface.getBoundingClientRect();
      const next = {
        top: Math.max(0, Math.floor(-rect.top / VIRTUAL_VIEWPORT_STEP_PX) * VIRTUAL_VIEWPORT_STEP_PX - VIRTUAL_ROW_BUFFER_PX),
        bottom: Math.max(0, Math.ceil((-rect.top + window.innerHeight) / VIRTUAL_VIEWPORT_STEP_PX) * VIRTUAL_VIEWPORT_STEP_PX + VIRTUAL_ROW_BUFFER_PX),
      };
      setVirtualViewport(prev => (
        prev.top === next.top && prev.bottom === next.bottom ? prev : next
      ));
    });
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    updateVirtualViewport();
    window.addEventListener('scroll', updateVirtualViewport, { passive: true });
    window.addEventListener('resize', updateVirtualViewport);
    return () => {
      window.removeEventListener('scroll', updateVirtualViewport);
      window.removeEventListener('resize', updateVirtualViewport);
    };
  }, [updateVirtualViewport]);

  useEffect(() => {
    updateVirtualViewport();
  }, [collapsedGroups, groups, holidays, updateVirtualViewport, viewportWidth, zoom]);

  // Drag-and-drop state
  type DragItem = { type: 'cohort'; groupIdx: number; rowIdx: number } | { type: 'group'; groupIdx: number };
  type CohortDropPosition = 'before' | 'after';
  type DragOverTarget =
    | { type: 'cohort'; groupIdx: number; rowIdx: number; position: CohortDropPosition }
    | { type: 'group'; groupIdx: number };
  const dragItem    = useRef<DragItem | null>(null);
  const [dragOver, setDragOver] = useState<DragOverTarget | null>(null);

  useEffect(() => {
    if (!classesOpen) return;

    const handlePointerDown = (event: PointerEvent) => {
      const target = event.target;
      if (target instanceof Node && classesButtonRef.current?.contains(target)) {
        return;
      }
      if (target instanceof Node && classesPopupRef.current?.contains(target)) {
        return;
      }
      setClassesOpen(false);
    };

    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, [classesOpen]);

  useEffect(() => {
    if (!notificationsOpen) return;

    const handlePointerDown = (event: PointerEvent) => {
      const target = event.target;
      if (target instanceof Node && notificationsButtonRef.current?.contains(target)) {
        return;
      }
      if (target instanceof Node && notificationsPopupRef.current?.contains(target)) {
        return;
      }
      setNotificationsOpen(false);
    };

    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, [notificationsOpen]);

  useEffect(() => {
    if (!classesOpen) return undefined;
    updateClassesPopupPosition();
    window.addEventListener('resize', updateClassesPopupPosition);
    window.addEventListener('scroll', updateClassesPopupPosition, true);
    return () => {
      window.removeEventListener('resize', updateClassesPopupPosition);
      window.removeEventListener('scroll', updateClassesPopupPosition, true);
    };
  }, [classesOpen, updateClassesPopupPosition]);

  useEffect(() => {
    if (!notificationsOpen) return undefined;
    updateNotificationsPopupPosition();
    window.addEventListener('resize', updateNotificationsPopupPosition);
    window.addEventListener('scroll', updateNotificationsPopupPosition, true);
    return () => {
      window.removeEventListener('resize', updateNotificationsPopupPosition);
      window.removeEventListener('scroll', updateNotificationsPopupPosition, true);
    };
  }, [notificationsOpen, updateNotificationsPopupPosition]);

  useEffect(() => {
    if (!classesOpen || !lastClassSelection) return;
    const timeout = window.setTimeout(() => {
      const selected = classesPopupRef.current?.querySelector('[data-class-selection-active="true"]');
      selected?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 80);
    return () => window.clearTimeout(timeout);
  }, [classesOpen, lastClassSelection]);

  const handleCohortDragStart = useCallback((e: React.DragEvent, groupIdx: number, rowIdx: number) => {
    e.stopPropagation();
    dragItem.current = { type: 'cohort', groupIdx, rowIdx };
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', `cohort:${groupIdx}:${rowIdx}`);
  }, []);

  const handleGroupDragStart = useCallback((e: React.DragEvent, groupIdx: number) => {
    dragItem.current = { type: 'group', groupIdx };
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', `group:${groupIdx}`);
  }, []);

  const handleDragOver = useCallback((e: React.DragEvent, target: typeof dragOver) => {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    setDragOver(target);
  }, []);

  const getCohortDropPosition = useCallback((e: React.DragEvent<Element>): CohortDropPosition => {
    const rect = e.currentTarget.getBoundingClientRect();
    return e.clientY < rect.top + rect.height / 2 ? 'before' : 'after';
  }, []);

  const handleDragLeave = useCallback(() => {
    setDragOver(null);
  }, []);

  const syncFixedScrollbarToTimeline = useCallback(() => {
    const el = scrollRef.current;
    const fixed = fixedScrollbarRef.current;
    if (!el || !fixed || typeof window === 'undefined') return;
    if (Math.abs(fixed.scrollLeft - el.scrollLeft) <= 1) return;

    fixedScrollbarSyncing.current = true;
    fixedScrollbarSyncedLeft.current = el.scrollLeft;
    fixed.scrollLeft = el.scrollLeft;
    window.requestAnimationFrame(() => {
      fixedScrollbarSyncing.current = false;
    });
  }, []);

  const updateFixedScrollbarBounds = useCallback(() => {
    if (typeof window === 'undefined') return;
    const el = scrollRef.current;
    if (!el) {
      setFixedScrollbarBounds(prev => prev.visible ? { ...prev, visible: false } : prev);
      return;
    }

    const rect = el.getBoundingClientRect();
    if (!rect.width) {
      setClassesOpen(false);
      setNotificationsOpen(false);
      setTooltip(null);
      setClashTip(null);
      setBadgeTip(null);
      setExtensionTip(null);
      setTutorConflictTip(null);
    }
    const containerRect = ganttContainerRef.current?.getBoundingClientRect();
    const surfaceRect = timelineSurfaceRef.current?.getBoundingClientRect();
    const ganttBottom = Math.min(
      rect.bottom,
      containerRect?.bottom ?? Number.POSITIVE_INFINITY,
      surfaceRect?.bottom ?? Number.POSITIVE_INFINITY,
    );
    const footerTop = document.querySelector('footer')?.getBoundingClientRect().top ?? Number.POSITIVE_INFINITY;
    const viewportPadding = 8;
    const left = Math.max(viewportPadding, rect.left);
    const right = Math.min(window.innerWidth - viewportPadding, rect.right);
    const width = Math.max(0, right - left);
    const timelineSpansViewportBottom = rect.top < window.innerHeight - 24 && ganttBottom > window.innerHeight + 24;
    const footerIsVisible = footerTop < window.innerHeight;
    const visible = el.scrollWidth > el.clientWidth + 1 && width > 64 && timelineSpansViewportBottom && !footerIsVisible;

    setFixedScrollbarBounds(prev => (
      prev.left === left && prev.width === width && prev.visible === visible
        ? prev
        : { left, width, visible }
    ));
  }, []);

  const handleTimelineScroll = useCallback(() => {
    const el = scrollRef.current;
    const header = headerTrackRef.current;
    if (!el || !header) return;

    syncFixedScrollbarToTimeline();
    updateVirtualViewport();

    if (headerScrollFrame.current !== null) {
      window.cancelAnimationFrame(headerScrollFrame.current);
    }

    headerScrollFrame.current = window.requestAnimationFrame(() => {
      header.style.transform = `translate3d(-${el.scrollLeft}px, 0, 0)`;
      headerScrollFrame.current = null;
    });
  }, [syncFixedScrollbarToTimeline, updateVirtualViewport]);

  const handleFixedScrollbarScroll = useCallback(() => {
    const el = scrollRef.current;
    const fixed = fixedScrollbarRef.current;
    if (!el || !fixed || fixedScrollbarSyncing.current) return;
    // An echoed scroll event must not interrupt navigation's smooth animation.
    if (fixedScrollbarSyncedLeft.current !== null && Math.abs(fixed.scrollLeft - fixedScrollbarSyncedLeft.current) <= 1) return;
    el.scrollLeft = fixed.scrollLeft;
    handleTimelineScroll();
  }, [handleTimelineScroll]);

  const handleTimelineWheel = useCallback((event: WheelEvent) => {
    const el = scrollRef.current;
    if (!el) return;

    if (event.shiftKey && Math.abs(event.deltaY) > Math.abs(event.deltaX)) {
      if (event.cancelable) event.preventDefault();
      el.scrollLeft += event.deltaY;
      handleTimelineScroll();
      return;
    }

    if (Math.abs(event.deltaY) > Math.abs(event.deltaX)) {
      if (event.cancelable) event.preventDefault();
      if (el.closest('.training-plan-comparison')) {
        el.scrollTop += event.deltaY;
        handleTimelineScroll();
      } else {
        window.scrollBy({ top: event.deltaY, left: 0, behavior: 'auto' });
      }
    }
  }, [handleTimelineScroll]);

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return undefined;

    el.addEventListener('wheel', handleTimelineWheel, { passive: false });
    return () => el.removeEventListener('wheel', handleTimelineWheel);
  }, [handleTimelineWheel]);

  const endTimelinePan = useCallback((event?: React.PointerEvent<HTMLDivElement>) => {
    const el = scrollRef.current;
    if (event && panState.current) {
      try {
        event.currentTarget.releasePointerCapture(panState.current.pointerId);
      } catch {
        // Pointer capture may already be released by the browser.
      }
    }
    panState.current = null;
    el?.classList.remove('is-panning');
    document.body.style.userSelect = '';
  }, []);

  const handleTimelinePointerDown = useCallback((event: React.PointerEvent<HTMLDivElement>) => {
    if (event.button !== 0 || event.pointerType !== 'mouse') return;
    const target = event.target;
    if (!(target instanceof HTMLElement)) return;
    if (target.closest('button,[role="button"],input,textarea,select,a,[draggable="true"]')) return;
    if (canMoveModuleDates && target.closest('[data-timeline-block-id]')) return;

    const el = scrollRef.current;
    if (!el) return;
    suppressModuleClickRef.current = false;
    panState.current = {
      pointerId: event.pointerId,
      x: event.clientX,
      y: event.clientY,
      scrollLeft: el.scrollLeft,
      scrollTop: el.scrollTop,
      localScroll: Boolean(el.closest('.training-plan-comparison')),
      windowY: window.scrollY,
    };
    el.classList.add('is-panning');
    document.body.style.userSelect = 'none';
  }, [canMoveModuleDates]);

  const handleTimelinePointerMove = useCallback((event: React.PointerEvent<HTMLDivElement>) => {
    const pan = panState.current;
    const el = scrollRef.current;
    if (!pan || !el) return;
    if (Math.abs(event.clientX - pan.x) <= 5 && Math.abs(event.clientY - pan.y) <= 5) return;

    event.preventDefault();
    event.currentTarget.setPointerCapture(pan.pointerId);
    suppressModuleClickRef.current = true;
    setTooltip(null);
    el.scrollLeft = pan.scrollLeft - (event.clientX - pan.x);
    if (pan.localScroll) el.scrollTop = pan.scrollTop - (event.clientY - pan.y);
    else window.scrollTo({ top: pan.windowY - (event.clientY - pan.y), left: window.scrollX, behavior: 'auto' });
    handleTimelineScroll();
  }, [handleTimelineScroll]);

  const handleCohortDrop = useCallback((e: React.DragEvent, toGroupIdx: number, toRowIdx: number) => {
    e.preventDefault();
    setDragOver(null);
    const item = dragItem.current;
    if (!item || item.type !== 'cohort') return;
    const position = getCohortDropPosition(e);
    if (
      item.groupIdx === toGroupIdx &&
      ((position === 'before' && item.rowIdx === toRowIdx) ||
        (position === 'after' && item.rowIdx === toRowIdx + 1))
    ) {
      return;
    }
    onReorderRow?.(item.groupIdx, item.rowIdx, toGroupIdx, toRowIdx, position);
    dragItem.current = null;
  }, [getCohortDropPosition, onReorderRow]);

  const handleGroupDrop = useCallback((e: React.DragEvent, toGroupIdx: number) => {
    e.preventDefault();
    setDragOver(null);
    const item = dragItem.current;
    if (!item || item.type !== 'group') return;
    if (item.groupIdx === toGroupIdx) return;
    onReorderGroup?.(item.groupIdx, toGroupIdx);
    dragItem.current = null;
  }, [onReorderGroup]);

  const handleDragEnd = useCallback(() => {
    dragItem.current = null;
    setDragOver(null);
  }, []);

  const toggleGroupCollapse = useCallback((groupId: string) => {
    setCollapsedGroups(prev => {
      const next = new Set(prev);
      if (next.has(groupId)) next.delete(groupId);
      else next.add(groupId);
      return next;
    });
  }, []);

  // Stretch the view end whenever module data extends beyond current window
  const dataEnd = useMemo(() => getMaxModuleEndDate(groups, holidays), [groups, holidays]);
  const effectiveEnd = useMemo(() => {
    if (!dataEnd) return viewWindow.end;
    const dec31 = new Date(dataEnd.getFullYear(), 11, 31);
    return dec31 > viewWindow.end ? dec31 : viewWindow.end;
  }, [dataEnd, viewWindow.end]);

  const handleZoomChange = useCallback((z: ZoomLevel) => {
    onZoomChange(z);
    setViewWindow(getDefaultViewWindow(z, groups, holidays, fitModules));
    setTooltip(null);
  }, [onZoomChange, groups, holidays, fitModules]);

  // A comparison toolbar can change zoom without using this timeline's buttons.
  const previousZoom = useRef(zoom);
  useEffect(() => {
    if (previousZoom.current === zoom) return;
    previousZoom.current = zoom;
    setViewWindow(getDefaultViewWindow(zoom, groups, holidays, fitModules));
    setTooltip(null);
  }, [zoom, groups, holidays, fitModules]);

  const effectiveViewWindow = useMemo(() => {
    const base = zoom === 'week' ? getNormalizedWeekWindow(viewWindow.start) : viewWindow;
    const end = fitModules && (zoom === 'week' || zoom === 'day') ? base.end : effectiveEnd > base.end ? effectiveEnd : base.end;
    if (dates.from && dates.to && dates.from > dates.to) return { start: base.start, end };
    const from = dates.from ? parseLocalDateOnly(dates.from) : null;
    const to = dates.to ? parseLocalDateOnly(dates.to) : null;
    return { start: from || (to && to < base.start ? to : base.start), end: to || (from && from > end ? from : end) };
  }, [viewWindow, zoom, effectiveEnd, fitModules, dates]);

  const cols = useMemo(() => {
    const columns = generateColumns(zoom, effectiveViewWindow.start, effectiveViewWindow.end);
    return referenceSource && (zoom === 'week' || zoom === 'day')
      ? columns.filter(column => { const day = new Date(column.startDate).getUTCDay(); return day >= 1 && day <= 5; })
      : columns;
  }, [zoom, effectiveViewWindow, referenceSource]);
  const totalWidth = useMemo(() => getTotalWidth(cols), [cols]);

  const initiallyPositionedRange = useRef('');
  useEffect(() => {
    const rangeKey = `${zoom}:${cols[0]?.startDate}:${cols[0]?.widthPx}`;
    if (initiallyPositionedRange.current === rangeKey) return;
    const position = getBlockPosition(todayKey, todayKey, cols);
    const el = scrollRef.current;
    if (!position || !el || !el.clientWidth) return;
    el.scrollLeft = Math.max(0, position.left - Math.max(0, el.clientWidth - leftW) / 2);
    initiallyPositionedRange.current = rangeKey;
    handleTimelineScroll();
  }, [cols, zoom, todayKey, leftW, handleTimelineScroll]);

  useEffect(() => {
    updateFixedScrollbarBounds();

    const el = scrollRef.current;
    let resizeObserver: ResizeObserver | undefined;
    if (el && typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        updateFixedScrollbarBounds();
        updateVirtualViewport();
        handleTimelineScroll();
      });
      resizeObserver.observe(el);
    }

    window.addEventListener('resize', updateFixedScrollbarBounds);
    window.addEventListener('scroll', updateFixedScrollbarBounds, true);
    return () => {
      resizeObserver?.disconnect();
      window.removeEventListener('resize', updateFixedScrollbarBounds);
      window.removeEventListener('scroll', updateFixedScrollbarBounds, true);
    };
  }, [leftW, totalWidth, updateFixedScrollbarBounds, updateVirtualViewport, handleTimelineScroll]);

  useEffect(() => {
    if (fixedScrollbarBounds.visible) {
      syncFixedScrollbarToTimeline();
    }
  }, [fixedScrollbarBounds.visible, leftW, syncFixedScrollbarToTimeline, totalWidth]);

  const pixelsPerDay = useMemo(() => {
    const first = cols[0];
    const last = cols[cols.length - 1];
    if (!first || !last) return 1;
    return Math.max(0.1, totalWidth / inclusiveDaysBetween(first.startDate, last.endDate));
  }, [cols, totalWidth]);
  const dayGridSize = useMemo(() => (
    zoom === 'day' ? Math.max(Math.round(cols[0]?.widthPx || 32), 16) : 14
  ), [cols, zoom]);

  const nowDate = todayKey;
  const nowPos  = getBlockPosition(nowDate, nowDate, cols);
  const isZoomedGrid = zoom === 'day';
  const emphasizeCohortBounds = zoom === 'year' || zoom === 'intake' || zoom === 'month' || zoom === 'week';

  const navigateToNow = useCallback(() => {
    setDates(emptyDateRange);
    const now = new Date();
    const targetDate = toLocalIsoDate(now);
    setTodayKey(targetDate);
    setClassesOpen(false);
    setNotificationsOpen(false);
    setTooltip(null);
    setPendingTimelineNavigation({ targetDate, centerDate: true });
    if (!getBlockPosition(targetDate, targetDate, cols)) {
      setViewWindow(previous => {
        if (zoom === 'week') return getNormalizedWeekWindow(now);
        if (zoom === 'day') return { start: shiftDateByDays(now, -14), end: shiftDateByDays(now, 28) };
        return {
          start: new Date(Math.min(previous.start.getTime(), new Date(now.getFullYear(), 0, 1).getTime())),
          end: new Date(Math.max(previous.end.getTime(), new Date(now.getFullYear(), 11, 31).getTime())),
        };
      });
    }
  }, [cols, zoom, setDates]);

  useEffect(() => {
    if (!pendingTimelineNavigation) return;

    if (pendingTimelineNavigation.centerDate) {
      const frame = window.requestAnimationFrame(() => {
        const el = scrollRef.current;
        const pos = getBlockPosition(pendingTimelineNavigation.targetDate, pendingTimelineNavigation.targetDate, cols);
        if (el && pos) {
          el.scrollTo({
            left: Math.max(0, pos.left - Math.max(0, el.clientWidth - leftW) / 2),
            behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
          });
        }
        setPendingTimelineNavigation(current => current === pendingTimelineNavigation ? null : current);
      });
      return () => window.cancelAnimationFrame(frame);
    }

    const { groupIdx, rowKey, targetDate } = pendingTimelineNavigation;
    const scrollToTarget = () => {
      const targetEl = rowKey
        ? ganttContainerRef.current?.querySelector(`[data-row-target="${rowKey}"]`)
        : groupIdx !== undefined
          ? ganttContainerRef.current?.querySelector(`[data-programme-target="${groupIdx}"]`)
          : null;
      targetEl?.scrollIntoView({ behavior: 'smooth', block: 'center', inline: 'nearest' });

      window.setTimeout(() => {
        const pos = targetDate ? getBlockPosition(targetDate, targetDate, cols) : null;
        const el = scrollRef.current;
        if (pos && el) {
          el.scrollTo({ left: Math.max(0, pos.left - 160), behavior: 'smooth' });
        }
      }, 120);
    };

    const frame = window.requestAnimationFrame(() => {
      window.requestAnimationFrame(scrollToTarget);
    });
    const clear = window.setTimeout(() => {
      setPendingTimelineNavigation(current =>
        current?.rowKey === rowKey && current.groupIdx === groupIdx && current.targetDate === targetDate ? null : current
      );
    }, 700);

    return () => {
      window.cancelAnimationFrame(frame);
      window.clearTimeout(clear);
    };
  }, [cols, leftW, pendingTimelineNavigation]);

  const isCurrentColumn = useCallback((startDate: string, endDate: string) => (
    startDate <= nowDate && endDate >= nowDate
  ), [nowDate]);

  useEffect(() => {
    if (!moduleDateDrag) return undefined;
    if (!canMoveModuleDates) {
      setModuleDateDrag(null);
      return undefined;
    }

    const handlePointerMove = (event: PointerEvent) => {
      setModuleDateDrag(current => {
        if (!current) return current;
        const nextDeltaDays = Math.round((event.clientX - current.startX) / pixelsPerDay);
        if (nextDeltaDays === current.deltaDays) return current;
        suppressModuleClickRef.current = true;
        setTooltip(null);
        setBadgeTip(null);
        setExtensionTip(null);
        setTutorConflictTip(null);
        return { ...current, deltaDays: nextDeltaDays };
      });
    };

    const handlePointerUp = () => {
      const drag = moduleDateDrag;
      setModuleDateDrag(null);
      if (!drag) return;
      window.setTimeout(() => {
        suppressModuleClickRef.current = false;
      }, 0);
      if (!drag.deltaDays || !onMoveModuleDates) return;
      const nextStartDate = shiftIsoDate(drag.originalStartDate, drag.deltaDays);
      const nextEndDate = shiftIsoDate(drag.originalEndDate, drag.deltaDays);
      void onMoveModuleDates(drag.groupIdx, drag.rowIdx, drag.blockId, nextStartDate, nextEndDate);
    };

    window.addEventListener('pointermove', handlePointerMove);
    window.addEventListener('pointerup', handlePointerUp, { once: true });
    window.addEventListener('pointercancel', handlePointerUp, { once: true });
    return () => {
      window.removeEventListener('pointermove', handlePointerMove);
      window.removeEventListener('pointerup', handlePointerUp);
      window.removeEventListener('pointercancel', handlePointerUp);
    };
  }, [canMoveModuleDates, moduleDateDrag, onMoveModuleDates, pixelsPerDay]);

  const getIsoWeekNumber = useCallback((date: Date) => {
    const d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
    const dayNum = d.getUTCDay() || 7;
    d.setUTCDate(d.getUTCDate() + 4 - dayNum);
    const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
    return Math.ceil((((d.getTime() - yearStart.getTime()) / 86400000) + 1) / 7);
  }, []);

  const isSpecialWeekDay = useCallback((date: Date) => {
    const isSunday = date.getDay() === 0;
    const isNewYearDay = date.getMonth() === 0 && date.getDate() === 1;
    return isSunday || isNewYearDay;
  }, []);

  const getGridColumnStyle = useCallback((c: typeof cols[number], idx: number) => {
    const isCurrent = isCurrentColumn(c.startDate, c.endDate);
    if (zoom === 'day') {
      if (isCurrent) {
        return {
          background: '#FFFFFF',
          borderColor: 'rgba(247,168,0,0.55)',
          cellOutline: 'inset 0 0 0 1px rgba(247,168,0,0.65)',
        };
      }
      if (c.isHighlighted) {
        return {
          background: '#FFFFFF',
          borderColor: 'rgba(203,213,225,0.36)',
          cellOutline: 'inset 0 0 0 1px rgba(203,213,225,0.52)',
        };
      }
      return {
        background: '#FFFFFF',
        borderColor: 'rgba(148,163,184,0.22)',
        cellOutline: 'inset 0 0 0 1px rgba(203,213,225,0.52)',
      };
    }

    if (zoom === 'week') {
      return {
        background: '#FFFFFF',
        borderColor: 'rgba(148,163,184,0.24)',
        cellOutline: undefined,
      };
    }

    return {
      background: c.isHighlighted ? 'rgba(247,168,0,0.04)' : 'transparent',
      borderColor: idx % 3 === 2 ? 'rgba(0,0,0,0.05)' : 'rgba(0,0,0,0.02)',
      cellOutline: undefined,
    };
  }, [isCurrentColumn, zoom]);

  const getTimelineSurfaceStyle = useCallback((baseBg: string) => {
    if (!isZoomedGrid) {
      return { background: baseBg };
    }

    const gridOffset = zoom === 'day' ? '-1px -1px, -1px -1px' : '0 0, 0 0';

    return {
      backgroundColor: '#FFFFFF',
      backgroundImage: [
        `repeating-linear-gradient(to right, rgba(148,163,184,0.16) 0 1px, transparent 1px ${dayGridSize}px)`,
      ].join(', '),
      backgroundSize: `${dayGridSize}px ${dayGridSize}px`,
      backgroundPosition: zoom === 'day' ? '-1px 0' : '0 0',
    };
  }, [dayGridSize, isZoomedGrid, zoom]);

  const handleDeleteRequest = useCallback(async (groupIdx: number, rowIdx: number, cohortLabel: string) => {
    if (!canDeleteCohorts) return;
    const result = await kbcSwal.fire({
      title: 'Delete Cohort?',
      html: `The cohort <strong>${cohortLabel}</strong> will be archived and hidden from the normal Training Plan view. It can be recovered by an administrator.`,
      icon: 'warning',
      showCancelButton: true,
      confirmButtonText: 'Delete Cohort',
      cancelButtonText: 'Cancel',
      reverseButtons: true,
      focusCancel: true,
    });
    if (!result.isConfirmed) return;

    void kbcSwal.fire({
      title: 'Deleting Cohort...',
      html: `Archiving <strong>${cohortLabel}</strong> from the training plan. Please wait.`,
      allowOutsideClick: false,
      allowEscapeKey: false,
      didOpen: () => {
        kbcSwal.showLoading();
      },
    });

    try {
      await onDeleteRow(groupIdx, rowIdx);
      await kbcSwal.fire({
        icon: 'success',
        title: 'Cohort Deleted',
        html: `<strong>${cohortLabel}</strong> was archived successfully.`,
        confirmButtonText: 'OK',
      });
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Unknown delete error';
      await kbcSwal.fire({
        icon: 'error',
        title: 'Cohort Not Deleted',
        html: `The cohort was not removed.<br /><br /><strong>Details:</strong> ${message}`,
        confirmButtonText: 'OK',
      });
    }
  }, [onDeleteRow, canDeleteCohorts]);

  const holidayPositions = useMemo(() =>
    holidays.map(h => ({ h, pos: getBlockPosition(h.startDate, h.endDate, cols) }))
      .filter(x => x.pos !== null),
  [holidays, cols]);

  const holidayDayPositions = useMemo(() => holidays.flatMap(h => (h.sourceHolidays ?? []).map(day => ({
    h, day,
    pos: getBlockPosition(day.startDate > h.startDate ? day.startDate : h.startDate,
      day.endDate < h.endDate ? day.endDate : h.endDate, cols),
  }))).filter(item => item.pos !== null), [holidays, cols]);

  const getHolidayPlan = useMemo(() => {
    const cache = new Map<string, SessionPlan>();
    return (blk: ModuleBlock, activeHolidays: Holiday[] = []) => {
      const key = buildSessionPlanCacheKey(blk, activeHolidays);
      const cached = cache.get(key);
      if (cached) return cached;
      const plan = buildHolidayAdjustedSessionPlan(blk, activeHolidays);
      cache.set(key, plan);
      return plan;
    };
  }, [groups, holidays]);

  const virtualProgrammeMetrics = useMemo(() => {
    let cursor = 0;
    return groups.map(grp => {
      const pairedRows = new Map<string, number>();
      if (mergedSources) grp.rows.forEach((row, index) => {
        if (row.mergeMatch) pairedRows.set(`${row.mergeMatch.id}:${row.planSource}`, index);
      });
      const isCollapsed = collapsedGroups.has(grp.id);
      const programmeTop = cursor;
      cursor += PROGRAMME_HEADER_H;
      const rows = grp.rows.map(row => {
        const selectedHolidayIds = new Set(row.holidayIds || []);
        const rowHolidays = holidays.filter(holiday => selectedHolidayIds.has(holiday.id));
        const ganttRows = isCollapsed ? [] : buildGanttRows(row.blks, rowHolidays, row.referenceGroupNames);
        const totalModuleH = ganttRows.reduce((sum, ganttRow) => sum + rowHeight(ganttRow), 0);
        const pairedRowIndex = mergedSources && row.mergeMatch
          ? pairedRows.get(`${row.mergeMatch.id}:${row.planSource === 'LMS' ? 'Current' : 'LMS'}`) ?? -1
          : -1;
        const height = pairedRowIndex >= 0 ? (row.planSource === 'LMS' ? 0 : MERGED_MODULE_H * 2)
          : 1 + cohortHeaderHeight + (totalModuleH || MODULE_H);
        const top = cursor;
        if (!isCollapsed) cursor += height;
        return {
          top,
          bottom: top + height,
          height,
          rowHolidays,
          ganttRows,
          totalModuleH,
          pairedRowIndex,
          leftLabels: buildLeftLabelEntries(ganttRows, customModules),
        };
      });
      if (!isCollapsed && grp.rows.length === 0) {
        cursor += MODULE_H;
      }
      return {
        top: programmeTop,
        bottom: cursor,
        rows,
      };
    });
  }, [collapsedGroups, groups, holidays, cohortHeaderHeight, mergedSources, customModules]);

  const rowClashMarkers = useMemo(() => {
    const moduleName = (blk: ModuleBlock) => getBlockDisplayName(blk, customModules);
    return groups.map(grp => grp.rows.map(row => {
      void grp;
      const selectedHolidayIds = new Set(row.holidayIds || []);
      const activeHolidays = selectedHolidayIds.size ? holidays.filter(holiday => selectedHolidayIds.has(holiday.id)) : [];
      const markers = new Map<string, ClashMarker>();
      const addMarker = (date: string, marker: Omit<ClashMarker, 'date'>) => {
        const markerKey = `${date}|${marker.type}`;
        const existing = markers.get(markerKey);
        if (!existing) {
          markers.set(markerKey, { date, ...marker });
          return;
        }
        existing.modules = Array.from(new Set([...existing.modules, ...marker.modules]));
        existing.cohorts = Array.from(new Set([...existing.cohorts, ...marker.cohorts]));
        existing.groups = Array.from(new Set([...existing.groups, ...marker.groups]));
        if (existing.type !== marker.type && marker.type === 'Replacement clash') existing.type = marker.type;
      };

      row.blks.forEach(blk => {
        const plan = getHolidayPlan(blk, activeHolidays);
        plan.skippedSessions.forEach(session => {
          const holidayLabels = session.holidays.map(holiday => holiday.label).join(', ');
          addMarker(session.date, {
            type: session.isExtension ? 'Replacement clash' : 'Holiday clash',
            modules: [moduleName(blk)],
            cohorts: [row.label],
            groups: [blk.groupName || row.label],
            explanation: `${moduleName(blk)} session falls within ${holidayLabels || 'a linked holiday range'}.`,
          });
        });
      });

      const tutorSessions: { blk: ModuleBlock; date: string; startTime: string; endTime: string; tutor: string }[] = [];
      row.blks.forEach(blk => {
        const plan = getHolidayPlan(blk, activeHolidays);
        const sessionSummary = getCurrentSessionSummary(blk, customModules, catalogModules, activeHolidays, plan);
        if (sessionSummary.isFinished) return;
        const tutors = splitPeople(blk.tutor || '').map(tutor => tutor.toLowerCase());
        if (!tutors.length) return;
        plan.sessions.filter(session => !session.isClash).forEach(session => {
          const startTime = blk.sessionStartTime || '09:00';
          const endTime = blk.sessionEndTime || '11:00';
          if (hasSessionEnded(session.date, endTime, new Date())) return;
          tutors.forEach(tutor => {
            tutorSessions.push({ blk, date: session.date, startTime, endTime, tutor });
          });
        });
      });
      forEachOverlappingTutorSessionPair(tutorSessions, (a, b) => {
        if (a.blk.id === b.blk.id) return;
        addMarker(a.date, {
          type: 'Tutor conflict',
          modules: [moduleName(a.blk), moduleName(b.blk)],
          cohorts: [row.label],
          groups: [a.blk.groupName || row.label, b.blk.groupName || row.label],
          explanation: 'The same tutor is scheduled for overlapping sessions.',
        });
      });

      return Array.from(markers.values()).sort((a, b) => a.date.localeCompare(b.date));
    }));
  }, [catalogModules, customModules, getHolidayPlan, groups, holidays]);

  const crossRowTutorConflictPairs = useMemo<TimelineTutorConflictPair[]>(() => {
    const moduleName = (blk: ModuleBlock) => getBlockDisplayName(blk, customModules);
    const tutorSessions: {
      blockId: string;
      rowKey: string;
      date: string;
      startTime: string;
      endTime: string;
      tutor: string;
      label: string;
      moduleColor: string;
      programmeName: string;
      cohortName: string;
      className: string;
    }[] = [];

    groups.forEach((grp, groupIdx) => {
      if (collapsedGroups.has(grp.id)) return;
      grp.rows.forEach((row, rowIdx) => {
        const rowKey = `${groupIdx}-${rowIdx}`;
        const selectedHolidayIds = new Set(row.holidayIds || []);
        const activeHolidays = selectedHolidayIds.size ? holidays.filter(holiday => selectedHolidayIds.has(holiday.id)) : [];
        row.blks.forEach(blk => {
          const plan = getHolidayPlan(blk, activeHolidays);
          const sessionSummary = getCurrentSessionSummary(blk, customModules, catalogModules, activeHolidays, plan);
          if (sessionSummary.isFinished) return;
          const tutors = splitPeople(blk.tutor || '').map(tutor => tutor.toLowerCase());
          if (!tutors.length) return;
          const startTime = blk.sessionStartTime || '09:00';
          const endTime = blk.sessionEndTime || '11:00';
          plan.sessions.filter(session => !session.isClash).forEach(session => {
            if (hasSessionEnded(session.date, endTime, new Date())) return;
            tutors.forEach(tutor => {
              tutorSessions.push({
                blockId: blk.id,
                rowKey,
                date: session.date,
                startTime,
                endTime,
                tutor,
                label: moduleName(blk),
                moduleColor: resolveBlockMeta(blk, customModules).bg || '#64748B',
                programmeName: grp.name.replace('\n', ' '),
                cohortName: row.label,
                className: (blk.groupName || row.label || 'Unassigned').trim(),
              });
            });
          });
        });
      });
    });

    const pairs: TimelineTutorConflictPair[] = [];
    const seen = new Set<string>();
    forEachOverlappingTutorSessionPair(tutorSessions, (a, b) => {
      if (a.blockId === b.blockId) return;
      if (a.rowKey === b.rowKey) return;
      const [firstId, secondId] = [a.blockId, b.blockId].sort();
      const key = `${a.tutor}|${firstId}|${secondId}`;
      if (seen.has(key)) return;
      seen.add(key);
      pairs.push({
        key,
        date: a.date,
        tutor: a.tutor,
        blockIds: [a.blockId, b.blockId],
        labels: [a.label, b.label],
        entries: [
          {
            moduleName: a.label,
            moduleColor: a.moduleColor,
            programmeName: a.programmeName,
            cohortName: a.cohortName,
            className: a.className,
            startTime: a.startTime,
            endTime: a.endTime,
            position: 'same row',
          },
          {
            moduleName: b.label,
            moduleColor: b.moduleColor,
            programmeName: b.programmeName,
            cohortName: b.cohortName,
            className: b.className,
            startTime: b.startTime,
            endTime: b.endTime,
            position: 'same row',
          },
        ],
      });
    });
    return pairs;
  }, [catalogModules, collapsedGroups, customModules, getHolidayPlan, groups, holidays]);

  const tutorConflictColorMap = useMemo(() => {
    const keys = new Set<string>();
    crossRowTutorConflictPairs.forEach(pair => keys.add(pair.key));

    groups.forEach((grp, groupIdx) => {
      if (collapsedGroups.has(grp.id)) return;
      grp.rows.forEach((row, rowIdx) => {
        void groupIdx;
        void rowIdx;
        const selectedHolidayIds = new Set(row.holidayIds || []);
        const activeHolidays = selectedHolidayIds.size ? holidays.filter(holiday => selectedHolidayIds.has(holiday.id)) : [];
        const tutorSessions: { blockId: string; date: string; startTime: string; endTime: string; tutor: string }[] = [];
        row.blks.forEach(blk => {
          const plan = getHolidayPlan(blk, activeHolidays);
          const sessionSummary = getCurrentSessionSummary(blk, customModules, catalogModules, activeHolidays, plan);
          if (sessionSummary.isFinished) return;
          const tutors = splitPeople(blk.tutor || '').map(tutor => tutor.toLowerCase());
          if (!tutors.length) return;
          const startTime = blk.sessionStartTime || '09:00';
          const endTime = blk.sessionEndTime || '11:00';
          plan.sessions.filter(session => !session.isClash).forEach(session => {
            if (hasSessionEnded(session.date, endTime, new Date())) return;
            tutors.forEach(tutor => {
              tutorSessions.push({ blockId: blk.id, date: session.date, startTime, endTime, tutor });
            });
          });
        });

        forEachOverlappingTutorSessionPair(tutorSessions, (a, b) => {
          if (a.blockId === b.blockId) return;
          const [firstId, secondId] = [a.blockId, b.blockId].sort();
          keys.add(`${a.tutor}|${firstId}|${secondId}`);
        });
      });
    });

    const colorMap = new Map<string, string>();
    Array.from(keys).sort().forEach((key, index) => {
      colorMap.set(key, tutorConflictColorAt(index));
    });
    return colorMap;
  }, [catalogModules, collapsedGroups, crossRowTutorConflictPairs, customModules, getHolidayPlan, groups, holidays]);

  const timelineLayoutSignature = useMemo(() => (
    groups.map(grp => [
      grp.id,
      collapsedGroups.has(grp.id) ? 'collapsed' : 'open',
      ...grp.rows.map(row => [
        row.id,
        ...row.blks.map(blk => [
          blk.id,
          blk.groupName || '',
          blk.startDate,
          blk.endDate,
        ].join(':')),
      ].join('|')),
    ].join('~')).join('||')
  ), [collapsedGroups, groups]);

  useEffect(() => {
    const measureConnectors = () => {
      const surface = timelineSurfaceRef.current;
      if (!surface || crossRowTutorConflictPairs.length === 0) {
        setCrossRowTutorConnectors(previous => previous.length ? [] : previous);
        return;
      }
      if (!surface.getClientRects().length) return;

      const surfaceRect = surface.getBoundingClientRect();
      const blockElements = new Map<string, HTMLElement>();
      surface.querySelectorAll<HTMLElement>('[data-timeline-block-id]').forEach(element => {
        if (element.dataset.timelineBlockId) {
          blockElements.set(element.dataset.timelineBlockId, element);
        }
      });

      const nextConnectors = crossRowTutorConflictPairs.flatMap((pair, index) => {
        const first = blockElements.get(pair.blockIds[0]);
        const second = blockElements.get(pair.blockIds[1]);
        const datePos = getBlockPosition(pair.date, pair.date, cols);
        if (!first || !second || !datePos) return [];

        const firstRect = first.getBoundingClientRect();
        const secondRect = second.getBoundingClientRect();
        const firstY = firstRect.top - surfaceRect.top + firstRect.height / 2;
        const secondY = secondRect.top - surfaceRect.top + secondRect.height / 2;
        const x = leftW + getDateCenter(datePos);
        const entries = pair.entries.map((entry, entryIndex) => ({
          ...entry,
          position: (entryIndex === 0 ? firstY : secondY) <= (entryIndex === 0 ? secondY : firstY) ? 'upper' : 'lower',
        } as TutorConflictEntry));
        const points = [
          { y: firstY, entry: entries[0] },
          { y: secondY, entry: entries[1] },
        ];

        return [{
          key: pair.key,
          x,
          top: Math.min(firstY, secondY),
          bottom: Math.max(firstY, secondY),
          labels: pair.labels,
          date: pair.date,
          tutor: pair.tutor,
          color: tutorConflictColorMap.get(pair.key) || tutorConflictColor(pair.key),
          points,
          entries,
        }];
      });

      setCrossRowTutorConnectors(nextConnectors);
    };

    const frame = window.requestAnimationFrame(measureConnectors);
    window.addEventListener('resize', measureConnectors);
    return () => {
      window.cancelAnimationFrame(frame);
      window.removeEventListener('resize', measureConnectors);
    };
  }, [cols, crossRowTutorConflictPairs, leftW, timelineLayoutSignature, tutorConflictColorMap, virtualViewport]);

  // ── Header rows ───────────────────────────────────────────────────────
  const classSummaries = useMemo<ClassSummary[]>(() => {
    const summaries = new Map<string, ClassSummary>();
    groups.forEach((grp, groupIdx) => {
      grp.rows.forEach((row, rowIdx) => {
        const rowClashes = rowClashMarkers[groupIdx]?.[rowIdx] || [];
        const selectedHolidayIds = new Set(row.holidayIds || []);
        const rowHolidays = selectedHolidayIds.size ? holidays.filter(holiday => selectedHolidayIds.has(holiday.id)) : [];
        row.blks.forEach(blk => {
          const className = (blk.groupName || row.label || 'Unnamed class').trim();
          const key = `${grp.id}|${row.id}|${blk.source === 'LMS' ? blk.id : className}`;
          const moduleLabel = getBlockDisplayName(blk, customModules);
          const modulePlan = getHolidayPlan(blk, rowHolidays);
          const moduleSessionSummary = getCurrentSessionSummary(blk, customModules, catalogModules, rowHolidays, modulePlan);
          const moduleExpiryWarning = moduleSessionSummary.isFinished ? null : getModuleExpiryWarning(modulePlan.effectiveEndDate, currentDate);
          const moduleTutorConflicts = rowClashes.filter(marker => (
            marker.type === 'Tutor conflict' &&
            marker.groups.includes(className) &&
            marker.modules.includes(moduleLabel)
          ));
          const moduleFirstClashDate = modulePlan.skippedSessions[0]?.date || moduleTutorConflicts[0]?.date || '';
          const moduleBreakdown = {
            label: moduleLabel,
            blockId: blk.id,
            dateRange: blk.startDate && modulePlan.effectiveEndDate ? `${formatDateShort(blk.startDate)} to ${formatDateShort(modulePlan.effectiveEndDate)}` : '',
            targetDate: moduleFirstClashDate || modulePlan.effectiveEndDate || blk.startDate || row.dateLbl || '',
            clashCount: modulePlan.originalClashedSessions + moduleTutorConflicts.length + modulePlan.extensionClashedSessions,
            isFinished: moduleSessionSummary.isFinished,
            expiryWarning: moduleExpiryWarning || undefined,
            holidayClashCount: modulePlan.originalClashedSessions,
            tutorConflictCount: moduleTutorConflicts.length,
            replacementClashCount: modulePlan.extensionClashedSessions,
          };
          const classClashes = rowClashes.filter(marker => (
            marker.groups.includes(className) ||
            (marker.groups.length === 0 && marker.cohorts.includes(row.label))
          ));
          const firstClashDate = moduleFirstClashDate || classClashes[0]?.date || '';
          const holidayClashCount = moduleBreakdown.holidayClashCount;
          const tutorConflictCount = moduleBreakdown.tutorConflictCount;
          const replacementClashCount = moduleBreakdown.replacementClashCount;
          const moduleClashCount = holidayClashCount + tutorConflictCount + replacementClashCount;
          const expiryWarningCount = moduleExpiryWarning ? 1 : 0;
          const existing = summaries.get(key);
          if (existing) {
            existing.moduleCount += 1;
            if (blk.startDate && (!existing.targetDate || blk.startDate < existing.targetDate)) {
              existing.targetDate = blk.startDate;
            }
            if (firstClashDate && (!existing.firstClashDate || firstClashDate < existing.firstClashDate)) {
              existing.firstClashDate = firstClashDate;
            }
            existing.clashCount += moduleClashCount;
            existing.holidayClashCount += holidayClashCount;
            existing.tutorConflictCount += tutorConflictCount;
            existing.replacementClashCount += replacementClashCount;
            existing.expiryWarningCount += expiryWarningCount;
            existing.moduleBreakdown.push(moduleBreakdown);
            return;
          }
          summaries.set(key, {
            key,
            groupIdx,
            rowIdx,
            className,
            programmeName: grp.name.replace('\n', ' '),
            cohortName: row.label,
            moduleCount: 1,
            color: row.color || blk.color || grp.color,
            dateRange: blk.startDate && modulePlan.effectiveEndDate ? `${formatDateShort(blk.startDate)} to ${formatDateShort(modulePlan.effectiveEndDate)}` : '',
            targetDate: blk.startDate || row.dateLbl || '',
            firstClashDate,
            clashCount: moduleClashCount,
            holidayClashCount,
            tutorConflictCount,
            replacementClashCount,
            expiryWarningCount,
            moduleBreakdown: [moduleBreakdown],
          });
        });
      });
    });
    return Array.from(summaries.values()).sort((a, b) => (
      (b.clashCount + b.expiryWarningCount > 0 ? 1 : 0) - (a.clashCount + a.expiryWarningCount > 0 ? 1 : 0) ||
      b.expiryWarningCount - a.expiryWarningCount ||
      a.className.localeCompare(b.className) ||
      a.programmeName.localeCompare(b.programmeName) ||
      a.cohortName.localeCompare(b.cohortName)
    ));
  }, [catalogModules, currentDate, customModules, getHolidayPlan, groups, holidays, rowClashMarkers]);

  const filteredClassSummaries = useMemo(() => {
    const q = classSearch.trim().toLowerCase();
    return classSummaries.filter(item => (
      (!q || item.className.toLowerCase().includes(q) ||
      item.programmeName.toLowerCase().includes(q) ||
      item.cohortName.toLowerCase().includes(q) ||
      item.moduleBreakdown.some(moduleItem => moduleItem.label.toLowerCase().includes(q)))
      && ((!dates.from && !dates.to) || item.moduleBreakdown.some(moduleItem => {
        const row = groups[item.groupIdx]?.rows[item.rowIdx];
        const block = row?.blks.find(block => block.id === moduleItem.blockId);
        const activeHolidays = holidays.filter(holiday => row?.holidayIds?.includes(holiday.id));
        return matchesDateRange(block?.startDate, block ? block.source === 'LMS' || referenceSource ? block.endDate : getHolidayPlan(block, activeHolidays).effectiveEndDate : undefined, dates.from, dates.to);
      }))
    ));
  }, [classSearch, classSummaries, groups, holidays, dates, getHolidayPlan, referenceSource]);

  const classNavigationGroups = useMemo(() => {
    const q = classSearch.trim();
    const grouped = new Map<string, { programmeName: string; items: ClassSummary[]; color: string; issueCount: number; expiryWarningCount: number; moduleCount: number }>();
    const completed: ClassSummary[] = [];

    filteredClassSummaries.forEach(item => {
      const activeModules = item.moduleBreakdown.filter(moduleItem => !moduleItem.isFinished || moduleItem.clashCount > 0 || moduleItem.expiryWarning || q);
      const isCompletedClass = item.moduleBreakdown.length > 0 && item.moduleBreakdown.every(moduleItem => moduleItem.isFinished) && item.clashCount === 0;
      if (isCompletedClass && !q) {
        completed.push(item);
        return;
      }
      const entry = grouped.get(item.programmeName) || {
        programmeName: item.programmeName,
        items: [],
        color: item.color,
        issueCount: 0,
        expiryWarningCount: 0,
        moduleCount: 0,
      };
      entry.items.push({ ...item, moduleBreakdown: activeModules });
      entry.issueCount += item.clashCount;
      entry.expiryWarningCount += item.expiryWarningCount;
      entry.moduleCount += activeModules.length;
      grouped.set(item.programmeName, entry);
    });

    return {
      active: Array.from(grouped.values()).sort((a, b) => b.expiryWarningCount - a.expiryWarningCount || b.issueCount - a.issueCount || a.programmeName.localeCompare(b.programmeName)),
      completed,
    };
  }, [classSearch, filteredClassSummaries]);

  const expiringModuleSummaries = useMemo<ExpiringModuleSummary[]>(() => {
    const items: ExpiringModuleSummary[] = [];
    groups.forEach((grp, groupIdx) => {
      grp.rows.forEach((row, rowIdx) => {
        const selectedHolidayIds = new Set(row.holidayIds || []);
        const rowHolidays = selectedHolidayIds.size ? holidays.filter(holiday => selectedHolidayIds.has(holiday.id)) : [];
        row.blks.forEach(blk => {
          const plan = getHolidayPlan(blk, rowHolidays);
          const sessionSummary = getCurrentSessionSummary(blk, customModules, catalogModules, rowHolidays, plan);
          if (sessionSummary.isFinished) return;
          const displayEndDate = sessionSummary.effectiveEndDate || blk.endDate;
          const warning = getModuleExpiryWarning(displayEndDate, currentDate);
          if (!warning) return;
          items.push({
            key: `${grp.id}|${row.id}|${blk.id}`,
            groupIdx,
            rowIdx,
            blockId: blk.id,
            moduleName: getBlockDisplayName(blk, customModules),
            programmeName: grp.name.replace('\n', ' '),
            cohortName: row.label,
            className: (blk.groupName || row.label || 'Unnamed class').trim(),
            startDate: blk.startDate,
            endDate: displayEndDate,
            targetDate: displayEndDate,
            color: blk.color || row.color || grp.color,
            warning,
          });
        });
      });
    });
    return items.sort((a, b) =>
      a.warning.daysRemaining - b.warning.daysRemaining ||
      a.endDate.localeCompare(b.endDate) ||
      a.moduleName.localeCompare(b.moduleName)
    );
  }, [catalogModules, currentDate, customModules, getHolidayPlan, groups, holidays]);

  const navigateToExpiringModule = useCallback((item: ExpiringModuleSummary) => {
    setNotificationsOpen(false);
    setClassesOpen(false);
    setCollapsedGroups(prev => {
      const next = new Set(prev);
      const groupId = groups[item.groupIdx]?.id;
      if (groupId) next.delete(groupId);
      return next;
    });

    const pairedRowIndex = virtualProgrammeMetrics[item.groupIdx]?.rows[item.rowIdx]?.pairedRowIndex ?? -1;
    const rowIdx = groups[item.groupIdx]?.rows[item.rowIdx]?.planSource === 'LMS' && pairedRowIndex >= 0 ? pairedRowIndex : item.rowIdx;
    const rowKey = `${item.groupIdx}-${rowIdx}`;
    setFocusedTimelineTarget({ rowKey, blockId: item.blockId });

    const [year, month, day] = item.targetDate.split('-').map(Number);
    const target = new Date(year || 1970, (month || 1) - 1, day || 1);
    if (!Number.isNaN(target.getTime())) {
      let nextWindow: { start: Date; end: Date };
      if (zoom === 'week') {
        nextWindow = getNormalizedWeekWindow(target);
      } else if (zoom === 'day') {
        nextWindow = { start: shiftDateByDays(target, -14), end: shiftDateByDays(target, 28) };
      } else if (zoom === 'month') {
        nextWindow = { start: new Date(target.getFullYear(), 0, 1), end: new Date(target.getFullYear(), 11, 31) };
      } else if (zoom === 'intake') {
        const intakeStartMonth = Math.floor(target.getMonth() / 4) * 4;
        nextWindow = { start: new Date(target.getFullYear(), intakeStartMonth, 1), end: new Date(target.getFullYear(), intakeStartMonth + 4, 0) };
      } else {
        nextWindow = { start: new Date(target.getFullYear(), 0, 1), end: new Date(target.getFullYear(), 11, 31) };
      }
      setViewWindow(nextWindow);
    }

    setPendingTimelineNavigation({ rowKey, targetDate: item.targetDate });
    window.setTimeout(() => setFocusedTimelineTarget(prev => prev?.rowKey === rowKey && prev.blockId === item.blockId ? null : prev), 2200);
  }, [groups, zoom, virtualProgrammeMetrics]);

  const navigateToClass = useCallback((item: ClassSummary, targetDateOverride?: string, moduleKey?: string, blockId?: string) => {
    setLastClassSelection({ classKey: item.key, moduleKey });
    setClassesOpen(false);
    setCollapsedGroups(prev => {
      const next = new Set(prev);
      const groupId = groups[item.groupIdx]?.id;
      if (groupId) next.delete(groupId);
      return next;
    });
    const pairedRowIndex = virtualProgrammeMetrics[item.groupIdx]?.rows[item.rowIdx]?.pairedRowIndex ?? -1;
    const rowIdx = groups[item.groupIdx]?.rows[item.rowIdx]?.planSource === 'LMS' && pairedRowIndex >= 0 ? pairedRowIndex : item.rowIdx;
    const rowKey = `${item.groupIdx}-${rowIdx}`;
    setFocusedTimelineTarget({ rowKey, blockId });

    const targetDate = targetDateOverride || item.firstClashDate || item.targetDate;
    if (targetDate) {
      const [year, month, day] = targetDate.split('-').map(Number);
      const target = new Date(year || 1970, (month || 1) - 1, day || 1);
      let nextWindow: { start: Date; end: Date };
      if (zoom === 'week') {
        nextWindow = getNormalizedWeekWindow(target);
      } else if (zoom === 'day') {
        nextWindow = { start: shiftDateByDays(target, -14), end: shiftDateByDays(target, 28) };
      } else if (zoom === 'month') {
        nextWindow = { start: new Date(target.getFullYear(), 0, 1), end: new Date(target.getFullYear(), 11, 31) };
      } else if (zoom === 'intake') {
        const intakeStartMonth = Math.floor(target.getMonth() / 4) * 4;
        nextWindow = { start: new Date(target.getFullYear(), intakeStartMonth, 1), end: new Date(target.getFullYear(), intakeStartMonth + 4, 0) };
      } else {
        nextWindow = { start: new Date(target.getFullYear(), 0, 1), end: new Date(target.getFullYear(), 11, 31) };
      }
      setViewWindow(nextWindow);
    }
    setPendingTimelineNavigation({ rowKey, targetDate: targetDate || item.targetDate || '' });

    window.setTimeout(() => setFocusedTimelineTarget(prev => prev?.rowKey === rowKey && prev.blockId === blockId ? null : prev), 2200);
  }, [groups, zoom, virtualProgrammeMetrics]);

  const navigateToProgramme = useCallback((items: ClassSummary[]) => {
    const target = [...items].sort((a, b) => b.clashCount - a.clashCount || a.targetDate.localeCompare(b.targetDate))[0];
    if (!target) return;
    setClassesOpen(false);
    setCollapsedGroups(prev => {
      const next = new Set(prev);
      const groupId = groups[target.groupIdx]?.id;
      if (groupId) next.delete(groupId);
      return next;
    });
    setFocusedTimelineTarget({ groupIdx: target.groupIdx });
    const targetDate = target.firstClashDate || target.targetDate || '';
    if (targetDate) {
      const [year, month, day] = targetDate.split('-').map(Number);
      const targetDay = new Date(year || 1970, (month || 1) - 1, day || 1);
      let nextWindow: { start: Date; end: Date };
      if (zoom === 'week') {
        nextWindow = getNormalizedWeekWindow(targetDay);
      } else if (zoom === 'day') {
        nextWindow = { start: shiftDateByDays(targetDay, -14), end: shiftDateByDays(targetDay, 28) };
      } else if (zoom === 'month') {
        nextWindow = { start: new Date(targetDay.getFullYear(), 0, 1), end: new Date(targetDay.getFullYear(), 11, 31) };
      } else if (zoom === 'intake') {
        const intakeStartMonth = Math.floor(targetDay.getMonth() / 4) * 4;
        nextWindow = { start: new Date(targetDay.getFullYear(), intakeStartMonth, 1), end: new Date(targetDay.getFullYear(), intakeStartMonth + 4, 0) };
      } else {
        nextWindow = { start: new Date(targetDay.getFullYear(), 0, 1), end: new Date(targetDay.getFullYear(), 11, 31) };
      }
      setViewWindow(nextWindow);
    }
    setPendingTimelineNavigation({ groupIdx: target.groupIdx, targetDate });
    window.setTimeout(() => setFocusedTimelineTarget(prev => prev?.groupIdx === target.groupIdx && !prev.rowKey ? null : prev), 2200);
  }, [groups, zoom]);

  const toggleClassProgramme = useCallback((programmeName: string) => {
    setCollapsedClassProgrammes(prev => {
      const next = new Set(prev);
      if (next.has(programmeName)) next.delete(programmeName);
      else next.add(programmeName);
      return next;
    });
  }, []);

  const renderHeaders = () => {
    if (zoom === 'month') {
      const yearGroups: { year: string; cols: typeof cols }[] = [];
      cols.forEach(c => {
        const yr = c.subLabel || '';
        const last = yearGroups[yearGroups.length - 1];
        if (last && last.year === yr) last.cols.push(c);
        else yearGroups.push({ year: yr, cols: [c] });
      });
      return (
        <>
          <div className="flex" style={{ borderBottom: '1px solid rgba(255,255,255,0.2)' }}>
            <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
            <div className="flex">
              {yearGroups.map((yg, i) => {
                const w = yg.cols.reduce((s, c) => s + c.widthPx, 0);
                const navyShades = ['#1B2A4A','#243560','#2E4482','#3D5A99'];
                return (
                  <div key={i} className="text-center font-bold py-2 border-r border-white/20 tracking-widest shrink-0"
                    style={{ width: w, background: navyShades[i % navyShades.length], color: '#fff', fontSize: '11px', letterSpacing: '0.12em' }}>
                    {yg.year}
                  </div>
                );
              })}
            </div>
          </div>
          <div className="flex" style={{ borderBottom: '1px solid #D1D5DB' }}>
            <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
            <div className="flex">
              {cols.map((c, i) => (
                <div key={c.key} className="text-center py-1 border-r border-gray-100 shrink-0"
                  style={{ width: c.widthPx, background: i % 2 === 0 ? '#fff' : 'rgba(0,0,0,0.015)' }}>
                  <span className="font-semibold" style={{ fontSize: '8px', color: '#9CA3AF' }}>{c.label}</span>
                </div>
              ))}
            </div>
          </div>
        </>
      );
    }

    if (zoom === 'intake') {
      const yearGroups: { year: string; cols: typeof cols }[] = [];
      cols.forEach(c => {
        const yr = c.label.split(' ')[0];
        const last = yearGroups[yearGroups.length - 1];
        if (last && last.year === yr) last.cols.push(c);
        else yearGroups.push({ year: yr, cols: [c] });
      });
      return (
        <>
          <div className="flex" style={{ borderBottom: '1px solid rgba(255,255,255,0.2)' }}>
            <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
            <div className="flex">
              {yearGroups.map((yg, i) => {
                const w = yg.cols.reduce((s, c) => s + c.widthPx, 0);
                const navyShades = ['#1B2A4A','#243560','#2E4482','#3D5A99'];
                return (
                  <div key={i} className="text-center font-bold py-2 border-r border-white/20 tracking-widest shrink-0"
                    style={{ width: w, background: navyShades[i % navyShades.length], color: '#fff', fontSize: '11px', letterSpacing: '0.12em' }}>
                    {yg.year}
                  </div>
                );
              })}
            </div>
          </div>
          <div className="flex" style={{ borderBottom: '1px solid #D1D5DB' }}>
            <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
            <div className="flex">
              {cols.map((c, i) => (
                <div key={c.key} className="text-center py-1.5 border-r border-gray-200 shrink-0"
                  style={{ width: c.widthPx, background: i % 2 === 0 ? '#F8FAFC' : '#fff' }}>
                  <span className="font-bold block" style={{ fontSize: '9px', color: '#374151' }}>{c.label.split(' ').slice(1).join(' ')}</span>
                  {c.subLabel && <span style={{ fontSize: '8px', color: '#9CA3AF' }}>{c.subLabel}</span>}
                </div>
              ))}
            </div>
          </div>
        </>
      );
    }

    if (zoom === 'year') {
      return (
        <div className="flex" style={{ borderBottom: '1px solid #D1D5DB' }}>
          <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
          <div className="flex">
            {cols.map((c, i) => {
              const navyShades = ['#1B2A4A','#243560','#2E4482','#3D5A99'];
              return (
                <div key={c.key} className="text-center font-bold py-3 border-r border-white/20 tracking-widest shrink-0"
                  style={{ width: c.widthPx, background: navyShades[i % navyShades.length], color: '#fff', fontSize: '13px', letterSpacing: '0.12em' }}>
                  {c.label}
                </div>
              );
            })}
          </div>
        </div>
      );
    }

    if (zoom === 'week') {
      const monthGroups: { label: string; cols: typeof cols }[] = [];
      cols.forEach(c => {
        const d = new Date(c.startDate);
        const label = `${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][d.getMonth()]} ${d.getFullYear()}`;
        const last = monthGroups[monthGroups.length - 1];
        if (last && last.label === label) last.cols.push(c);
        else monthGroups.push({ label, cols: [c] });
      });

      return (
        <>
          <div className="flex" style={{ borderBottom: '1px solid #E5E7EB' }}>
            <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
            <div className="flex">
              {monthGroups.map((mg, i) => {
                const w = mg.cols.reduce((s, c) => s + c.widthPx, 0);
                const navyShades = ['#1B2A4A','#243560','#2E4482','#3D5A99'];
                return (
                  <div
                    key={mg.label}
                    className="text-center font-bold py-2 border-r border-white/20 shrink-0"
                    style={{ width: w, background: navyShades[i % navyShades.length], color: '#fff', fontSize: '12px' }}
                  >
                    {mg.label}
                  </div>
                );
              })}
            </div>
          </div>
          <div className="flex" style={{ borderBottom: '1px solid #D1D5DB' }}>
            <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
            <div className="flex">
              {cols.map((c, i) => {
                const start = new Date(c.startDate);
                const isSpecial = isSpecialWeekDay(start);
                const isToday = isCurrentColumn(c.startDate, c.endDate);
                const weekNumber = i === 0 ? getIsoWeekNumber(start) : null;
                return (
                  <div
                    key={c.key}
                    className="text-center py-1.5 border-r shrink-0 flex flex-col items-center justify-center bg-white"
                    style={{ width: c.widthPx, minHeight: 44, borderColor: '#E2E8F0' }}
                  >
                    <span style={{ fontSize: '7px', color: isSpecial ? '#D00000' : '#6B7280', fontWeight: 700 }}>
                      {start.toLocaleDateString('en-GB', { weekday: 'short' })}
                    </span>
                    <span style={{ fontSize: '11px', lineHeight: 1.05, fontWeight: 800, color: isSpecial ? '#D00000' : '#1F2937' }}>
                      {start.getDate()}
                    </span>
                    <span style={{ fontSize: '6px', fontWeight: 700, color: isSpecial ? '#D00000' : '#9CA3AF' }}>
                      {start.toLocaleDateString('en-GB', { month: 'short' })}
                    </span>
                    {start.getMonth() === 0 && start.getDate() === 1 && (
                      <span className="mt-0.5" style={{ fontSize: '5px', color: '#D00000', fontWeight: 800 }}>
                        New Year
                      </span>
                    )}
                    {weekNumber && (
                      <span className="mt-0.5" style={{ fontSize: '5px', color: '#2563EB', fontWeight: 800 }}>
                        {`WEEK ${weekNumber}`}
                      </span>
                    )}
                    {isToday && (
                      <span className="mt-0.5 rounded-full px-1 py-px" style={{ fontSize: '5px', background: '#F7A800', color: '#1B2A4A', fontWeight: 800 }}>
                        TODAY
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </>
      );
    }

    // day
    const monthGroups: { label: string; cols: typeof cols }[] = [];
    cols.forEach(c => {
      const d = new Date(c.startDate);
      const ml = `${['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][d.getMonth()]} ${d.getFullYear()}`;
      const last = monthGroups[monthGroups.length - 1];
      if (last && last.label === ml) last.cols.push(c);
      else monthGroups.push({ label: ml, cols: [c] });
    });
    return (
      <>
        <div className="flex" style={{ borderBottom: '1px solid #E5E7EB' }}>
          <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
          <div className="flex">
            {monthGroups.map((mg, i) => {
              const w = mg.cols.reduce((s, c) => s + c.widthPx, 0);
              const navyShades = ['#1B2A4A','#243560','#2E4482','#3D5A99'];
              return (
                <div key={i} className="text-center font-bold py-2 border-r border-white/20 shrink-0"
                  style={{ width: w, background: navyShades[i % navyShades.length], color: '#fff', fontSize: '12px' }}>
                  {mg.label}
                </div>
              );
            })}
          </div>
        </div>
        <div className="flex" style={{ borderBottom: '1px solid #D1D5DB' }}>
          <div style={{ width: leftW, flexShrink: 0, borderRight: '1px solid #E5E7EB', background: '#F8FAFC', position: 'sticky', left: 0, zIndex: 20 }} />
          <div className="flex">
            {cols.map((c, i) => (
              <div key={c.key} className="text-center py-1 border-r shrink-0 flex flex-col items-center justify-center"
                style={{ width: c.widthPx, ...getGridColumnStyle(c, i), boxShadow: getGridColumnStyle(c, i).cellOutline }}>
                <span style={{ fontSize: '8px', color: isCurrentColumn(c.startDate, c.endDate) ? '#C2410C' : '#9CA3AF', fontWeight: isCurrentColumn(c.startDate, c.endDate) ? 800 : 600 }}>
                  {c.subLabel}
                </span>
                <span style={{ fontSize: '10px', color: isCurrentColumn(c.startDate, c.endDate) ? '#1B2A4A' : '#374151', fontWeight: 800 }}>
                  {c.label}
                </span>
                {isCurrentColumn(c.startDate, c.endDate) && (
                  <span className="mt-0.5 rounded-full px-1.5 py-px" style={{ fontSize: '7px', background: '#F7A800', color: '#1B2A4A', fontWeight: 800 }}>
                    TODAY
                  </span>
                )}
              </div>
            ))}
          </div>
        </div>
      </>
    );
  };

  // ── Render a single module block bar ─────────────────────────────────
  const renderBar = (
    blk: ModuleBlock,
    cohortLabel: string,
    cohortColor: string,
    grp: ProgrammeGroup,
    groupIdx: number,
    rowIdx: number,
    activeHolidays: Holiday[],
    topPx: number,
    heightPx: number,
  ) => {
    const barReferenceSource = blk.source ?? referenceSource;
    const rowTargetKey = `${groupIdx}-${rowIdx}`;
    const isFocusedModule = focusedTimelineTarget?.rowKey === rowTargetKey && focusedTimelineTarget.blockId === blk.id;
    const activeDateDrag = moduleDateDrag?.groupIdx === groupIdx && moduleDateDrag.rowIdx === rowIdx && moduleDateDrag.blockId === blk.id ? moduleDateDrag : null;
    const renderBlk = activeDateDrag?.deltaDays
      ? {
          ...blk,
          startDate: shiftIsoDate(activeDateDrag.originalStartDate, activeDateDrag.deltaDays),
          endDate: shiftIsoDate(activeDateDrag.originalEndDate, activeDateDrag.deltaDays),
        }
      : blk;
    const holidayPlan = getHolidayPlan(renderBlk, activeHolidays);
    const sessionSummary = getCurrentSessionSummary(renderBlk, customModules, catalogModules, activeHolidays, holidayPlan);
    const displayEndDate = barReferenceSource ? renderBlk.endDate : sessionSummary.effectiveEndDate || renderBlk.endDate;
    if (!matchesDateRange(renderBlk.startDate, displayEndDate, dates.from, dates.to)) return null;
    const pos = getBlockPosition(renderBlk.startDate, displayEndDate, cols);
    if (!pos) return null;
    const extensionStartDate = sessionSummary.baselineEndDate && displayEndDate > sessionSummary.baselineEndDate
      ? nextIsoDate(sessionSummary.baselineEndDate)
      : '';
    const extensionPos = extensionStartDate && extensionStartDate <= displayEndDate
      ? getBlockPosition(extensionStartDate, displayEndDate, cols)
      : null;
    const extensionStyle = extensionPos
      ? {
          left: Math.max(0, extensionPos.left - pos.left),
          width: Math.max(0, Math.min(extensionPos.width, pos.left + pos.width - extensionPos.left)),
        }
      : null;
    const mod = resolveBlockMeta(blk, customModules);
    const extensionPlan = extensionStyle ? holidayPlan : null;
    const extensionWeeks = Math.max(1, Math.round((sessionSummary.extensionDays || 0) / 7));
    const extensionReasons = extensionPlan
      ? Array.from(new Set(extensionPlan.skippedSessions.flatMap(session =>
          session.holidays.map(holiday =>
            `${holiday.label}: Session ${session.originalNumber} shifted from ${formatDateShort(session.date)}`
          )
        )))
      : [];
    const overlaps = activeHolidays.filter(holiday => rangesOverlap(renderBlk.startDate, displayEndDate, holiday.startDate, holiday.endDate));
    const tutorConflictMarkers = (rowClashMarkers[groupIdx]?.[rowIdx] || []).filter(marker => (
      marker.type === 'Tutor conflict'
      && marker.modules.includes(mod.lbl)
      && marker.groups.includes(blk.groupName || cohortLabel)
    ));
    const hasTutorConflict = !sessionSummary.isFinished && tutorConflictMarkers.length > 0;
    const coachLabel = (blk.coachName || '').trim();
    const tutorLabel = (blk.tutor || '').trim();
    const coverageItems = getBlockCoverageItems(renderBlk, tutorProfiles, activeHolidays, holidayPlan);
    const firstCoverage = coverageItems[0];
    const coverageMarkers = coverageItems.map(item => {
      const datePos = getBlockPosition(item.date, item.date, cols);
      const left = datePos ? getDateCenter(datePos) - pos.left : 8;
      return {
        item,
        left: clampMarkerCenter(left, pos.width),
      };
    });
    const personLabel = tutorLabel || (barReferenceSource ? 'Tutor not assigned' : coachLabel);
    const personRole = tutorLabel || barReferenceSource ? 'Tutor' : coachLabel ? 'Coach' : '';
    const showPerson = pos.width > 78 && Boolean(personLabel);
    const expiryWarning = sessionSummary.isFinished ? null : getModuleExpiryWarning(displayEndDate, currentDate);
    const sessionLabel = sessionSummary.isFinished
      ? 'Finished'
      : sessionSummary.total === 0
      ? 'No sessions'
      : sessionSummary.hasRealName
      ? `S${sessionSummary.number}: ${sessionSummary.name}`
      : `S${sessionSummary.number}: no saved name`;
    const sessionProgressLabel = barReferenceSource ? `Tutor: ${tutorLabel || 'Not assigned'}` : sessionSummary.total === 0
      ? 'No sessions'
      : sessionSummary.isFinished
      ? `${sessionSummary.total}/${sessionSummary.total} sessions complete`
      : `${sessionSummary.completed}/${sessionSummary.total} done`;
    const showStackedSessionProgress = pos.width > 72;
    const stackLabel = false;
    const rowId = grp.rows[rowIdx]?.id;
    // Current plan: keyed by cohort + module block. LMS plan: keyed by the LMS module id.
    const learnerCount = mergedSources
      ? undefined
      : barReferenceSource
      ? (blk.moduleCatalogueId ? moduleLearnerCounts?.get(moduleLearnerCountKey('lms', blk.moduleCatalogueId)) : undefined)
      : rowId ? moduleLearnerCounts?.get(moduleLearnerCountKey(rowId, blk.id)) : undefined;
    const learnerCountLabel = learnerCount ? `${learnerCount.selected}/${learnerCount.total ?? '?'}` : '';
    const learnerCountTitle = !learnerCount
      ? ''
      : barReferenceSource
      ? `${learnerCount.selected} learner${learnerCount.selected === 1 ? '' : 's'} assigned to this module in the LMS. ${learnerCount.total === null ? 'No LMS cohort is linked to this module.' : `The LMS cohort has ${learnerCount.total} learner${learnerCount.total === 1 ? '' : 's'}.`}`
      : `${learnerCount.selected} of ${learnerCount.total ?? 0} cohort learner${learnerCount.total === 1 ? '' : 's'} assigned to this module. The cohort total is every learner assigned to any of its modules.`;
    const showLearnerCount = Boolean(learnerCountLabel) && pos.width > 56;
    const canOpenModuleLearners = Boolean(onViewModuleLearners && (barReferenceSource ? blk.moduleCatalogueId : rowId));
    const learnerCountStyle = {
      display: 'inline-flex',
      alignItems: 'baseline',
      gap: 3,
      flexShrink: 0,
      color: mod.tx,
      background: 'rgba(255,255,255,0.2)',
      border: '1px solid rgba(255,255,255,0.35)',
      borderRadius: 4,
      padding: '0 5px',
      opacity: learnerCount?.selected === 0 ? 0.75 : 1,
      lineHeight: '14px',
      whiteSpace: 'nowrap',
      fontVariantNumeric: 'tabular-nums',
    } as const;
    const learnerCountContent = learnerCount && (
      <>
        <i className="ri-group-line" aria-hidden="true" style={{ fontSize: '10px', lineHeight: 1, alignSelf: 'center' }} />
        <span style={{ fontSize: '10px', fontWeight: 900 }}>{learnerCountLabel}</span>
        {pos.width > 150 && <span style={{ fontSize: '9px', fontWeight: 700, opacity: 0.8 }}>learners</span>}
      </>
    );
    const showBadgeTip = (event: ReactMouseEvent, data: Omit<BadgeTooltipData, 'x' | 'y'>) => {
      setTooltip(null);
      setClashTip(null);
      setBadgeTip({ ...data, x: event.clientX, y: event.clientY });
    };
    const moveBadgeTip = (event: ReactMouseEvent) => {
      scheduleFloatingTipMove('badge', event.clientX, event.clientY);
    };
    const showCoverageTip = (event: ReactMouseEvent) => {
      event.stopPropagation();
      if (!coverageItems.length) return;
      setTooltip(null);
      setClashTip(null);
      setExtensionTip(null);
      const coveredCount = coverageItems.filter(item => item.coverageTutor).length;
      showBadgeTip(event, {
        type: 'coverage',
        title: coveredCount === coverageItems.length ? 'Coverage assigned' : 'Coverage required',
        tone: firstCoverage?.coverageTutor
          ? { header: '#059669', border: '#A7F3D0', text: '#047857' }
          : { header: '#D97706', border: '#FDE68A', text: '#92400E' },
        summary: `${coverageItems.length} coverage session${coverageItems.length === 1 ? '' : 's'} for ${mod.lbl}.`,
        rows: coverageItems.map(item => [
          `Session ${item.sessionNumber} (${formatDateShort(item.date)}): ${item.assignedTutor} unavailable`,
          item.coverageTutor ? `covered by ${item.coverageTutor}` : 'coverage required',
          item.reason ? `Reason: ${item.reason}` : '',
        ].filter(Boolean).join(' - ')),
      });
    };
    const openConflictFix = (event: { stopPropagation: () => void }) => {
      event.stopPropagation();
      if (!canManageCohorts) return;
      setTooltip(null);
      setBadgeTip(null);
      setClashTip(null);
      onEditRow(groupIdx, rowIdx, blk.id, true);
    };
    const showExtensionTip = (event: ReactMouseEvent) => {
      event.stopPropagation();
      if (!extensionStyle) return;
      setTooltip(null);
      setClashTip(null);
      setBadgeTip(null);
      setExtensionTip({
        moduleName: mod.lbl,
        expectedEndDate: sessionSummary.baselineEndDate,
        actualEndDate: displayEndDate,
        extensionWeeks,
        affectedSessions: sessionSummary.allAffected,
        reasons: extensionReasons,
        x: event.clientX,
        y: event.clientY,
      });
    };
    const startModuleDateDrag = (event: React.PointerEvent<HTMLDivElement>) => {
      if (!canMoveModuleDates || event.button !== 0) return;
      const target = event.target;
      if (target instanceof HTMLElement && target.closest('button,[role="button"]')) return;
      event.stopPropagation();
      setTooltip(null);
      setBadgeTip(null);
      setClashTip(null);
      setExtensionTip(null);
      setTutorConflictTip(null);
      suppressModuleClickRef.current = false;
      setModuleDateDrag({
        groupIdx,
        rowIdx,
        blockId: blk.id,
        startX: event.clientX,
        deltaDays: 0,
        originalStartDate: blk.startDate,
        originalEndDate: blk.endDate,
      });
    };

    return (
      <div
        key={blk.id}
        data-timeline-block-id={blk.id}
        data-source={barReferenceSource ?? (mergedSources ? 'Current' : undefined)}
        title={barReferenceSource ? `LMS: ${mod.lbl}. Start: ${blk.startDate}. End: ${blk.endDate}. Source module ID: ${blk.moduleCatalogueId}. Tutor: ${tutorLabel || 'Not assigned'}.${blk.startDateSource === 'created_at' ? ' From created_at (start_date missing).' : ''}${blk.endDateSource === 'weeks' ? ` End estimated from ${blk.lmsWeeks} week${blk.lmsWeeks === 1 ? '' : 's'} (end_date missing).` : ''}${blk.lmsHolidayDelayWeeks ? ` Original LMS dates: ${blk.lmsOriginalStartDate} to ${blk.lmsOriginalEndDate}. Holiday delay: ${blk.lmsHolidayDelayWeeks} week${blk.lmsHolidayDelayWeeks === 1 ? '' : 's'}.` : ''}` : undefined}
        className={`absolute z-10 transition-all ${canMoveModuleDates ? 'cursor-grab active:cursor-grabbing' : 'cursor-pointer'} ${coverageItems.length > 0 ? 'overflow-visible' : 'overflow-hidden'}`}
        style={{
          left: pos.left,
          width: pos.width,
          top: topPx,
          height: heightPx,
          background: mod.bg,
          borderRadius: 3,
          outline: isFocusedModule ? '3px solid #DC2626' : hasTutorConflict ? '2px solid #F7A800' : barReferenceSource === 'LMS' ? '2px solid #115e59' : 'none',
          outlineOffset: isFocusedModule ? '2px' : hasTutorConflict || barReferenceSource === 'LMS' ? '1px' : '0',
          boxShadow: isFocusedModule ? '0 0 0 4px rgba(220,38,38,0.16), 0 8px 18px rgba(15,23,42,0.22)' : barReferenceSource === 'LMS' ? '0 0 0 1px #FFFFFF' : undefined,
          display: 'flex',
          alignItems: 'center',
          opacity: activeDateDrag ? 0.9 : 1,
        }}
        onPointerDown={startModuleDateDrag}
        onMouseEnter={e => {
          if (moduleDateDrag) return;
          setClashTip(null);
          setExtensionTip(null);
          setTooltip({ referenceSource: barReferenceSource, blk: renderBlk, cohortLabel, cohortColor, programmeName: grp.name, programmeColor: grp.color, holidays: overlaps, holidayPlan, x: e.clientX, y: e.clientY, customModules, tutorProfiles });
        }}
        onMouseLeave={() => {
          setTooltip(null);
        }}
        onMouseMove={e => scheduleFloatingTipMove('tooltip', e.clientX, e.clientY)}
        onClick={() => {
          if (suppressModuleClickRef.current || activeDateDrag) {
            suppressModuleClickRef.current = false;
            return;
          }
          if (!canManageCohorts) {
            if ((barReferenceSource || mergedSources) && onViewMonthlyBreakdown) {
              setTooltip(null);
              onViewMonthlyBreakdown(groupIdx, rowIdx, blk.id);
            }
            return;
          }
          setTooltip(null);
          if (onEditCatalogModule) {
            setEditChoice({
              blk,
              moduleLabel: mod.lbl,
              programmeName: grp.name.replace('\n', ' '),
              cohortLabel,
              groupIdx,
              rowIdx,
              catalogModule: resolveCatalogModuleForBlock(blk, customModules, catalogModules),
            });
            return;
          }
          onEditRow(groupIdx, rowIdx, blk.id);
        }}
      >
        {canAddCohorts && onCloneModule && pos.width > 42 && (
          <button
            type="button"
            onClick={event => {
              event.stopPropagation();
              setTooltip(null);
              onCloneModule(groupIdx, rowIdx, blk.id);
            }}
            title="Clone module"
            className="absolute left-1 top-1 z-[9] flex h-4 w-4 items-center justify-center rounded bg-white/90 text-slate-600 shadow-sm transition-all hover:scale-110 hover:bg-white hover:text-kbc-navy"
          >
            <i className="ri-file-copy-line" style={{ fontSize: '9px', lineHeight: 1 }} />
          </button>
        )}
        {extensionStyle && extensionStyle.width > 3 && (
          <div
            className="absolute inset-y-0"
            onMouseEnter={showExtensionTip}
            onMouseMove={event => {
              event.stopPropagation();
              scheduleFloatingTipMove('extension', event.clientX, event.clientY);
            }}
            onMouseLeave={() => setExtensionTip(null)}
            style={{
              left: extensionStyle.left,
              width: extensionStyle.width,
              background:
                'repeating-linear-gradient(135deg, rgba(255,255,255,0.24) 0 6px, rgba(255,255,255,0.08) 6px 12px)',
              borderLeft: '2px solid rgba(255,255,255,0.55)',
              boxShadow: 'inset 0 0 0 9999px rgba(15,23,42,0.08)',
              zIndex: 2,
            }}
          />
        )}
        {pos.width > 30 && (
          <div
            className="relative z-[1] min-w-0 w-full select-none"
            style={{ padding: `${0} ${hasTutorConflict ? 18 : 8}px 0 ${coverageItems.length > 0 ? 24 : 8}px`, display: 'flex', alignItems: 'center', gap: 6, overflow: 'hidden' }}
          >
            <div className="min-w-0 flex-1" style={{ color: mod.tx, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: showStackedSessionProgress ? 2 : 0 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 4, minWidth: 0, overflow: 'hidden' }}>
            {/* Module name */}
            <span style={{ color: mod.tx, fontSize: '11px', fontWeight: 800, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', minWidth: 0 }}>
              {mergedSources ? getMergedCardLabel(mod.lbl, tutorLabel) : mod.lbl}
            </span>

            {/* Tutor/coach */}
            {showPerson && !barReferenceSource && !mergedSources && (
              <span
                title={`${personRole}: ${personLabel}`}
                style={{ color: mod.tx, fontSize: '9px', fontWeight: 700, opacity: 0.82, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', minWidth: 28, maxWidth: '46%', flexShrink: 1 }}
              >
                - {personLabel}
              </span>
            )}

              </div>
              {mergedSources && <MergedTutorDates tutor={barReferenceSource ? tutorLabel : tutorDisplayName(blk, tutorProfiles)}
                startDate={renderBlk.startDate} endDate={displayEndDate} startDateSource={renderBlk.startDateSource} />}
              {((barReferenceSource ? !mergedSources : showStackedSessionProgress) || showLearnerCount) && (
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, minWidth: 0 }}>
              {/* Assigned learners vs cohort total */}
              {showLearnerCount && learnerCount && (canOpenModuleLearners ? (
                <button
                  type="button"
                  title={`${learnerCountTitle} Click to see the learners.`}
                  aria-label={learnerCountTitle}
                  data-testid="module-learner-count"
                  onClick={event => {
                    event.stopPropagation();
                    if (!onViewModuleLearners) return;
                    setTooltip(null);
                    onViewModuleLearners({
                      lmsModuleId: barReferenceSource ? blk.moduleCatalogueId || undefined : undefined,
                      cohortId: rowId || '',
                      moduleBlockId: blk.id,
                      moduleLabel: mod.lbl,
                      programmeName: grp.name.replace('\n', ' '),
                      cohortLabel,
                    });
                  }}
                  onMouseEnter={event => { event.stopPropagation(); setTooltip(null); }}
                  onMouseMove={event => event.stopPropagation()}
                  className="cursor-pointer transition-[filter] hover:brightness-110 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-white"
                  style={learnerCountStyle}
                >
                  {learnerCountContent}
                </button>
              ) : (
                <span title={learnerCountTitle} aria-label={learnerCountTitle} data-testid="module-learner-count" style={learnerCountStyle}>
                  {learnerCountContent}
                </span>
              ))}
              {(barReferenceSource ? !mergedSources : showStackedSessionProgress) && (
                <span
                  title={barReferenceSource ? sessionProgressLabel : `${sessionSummary.isFinished ? 'Finished module' : sessionSummary.total === 0 ? 'No sessions' : `Current session ${sessionSummary.number}/${sessionSummary.total}`} - ${sessionSummary.completed}/${sessionSummary.total} completed${sessionSummary.allAffected ? ` - ${sessionSummary.allAffected} holiday clash${sessionSummary.allAffected !== 1 ? 'es' : ''}` : ''}${expiryWarning ? ` - ${expiryWarning.title}` : ''} - ${sessionSummary.date}${coachLabel ? ` - Coach: ${coachLabel}` : ''}${tutorLabel ? ` - Tutor: ${tutorLabel}` : ''}`}
                  style={{
                    color: mod.tx,
                    fontSize: '9px',
                    fontWeight: 800,
                    opacity: 0.9,
                    whiteSpace: 'nowrap',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                  }}
                >
                  {sessionProgressLabel}
                </span>
              )}
              </div>
              )}
            </div>

            {/* Dates */}
            {!mergedSources && pos.width > 180 && renderBlk.startDate && displayEndDate && (
              <span
                style={{
                  color: mod.tx,
                  fontSize: '9px',
                  fontWeight: 700,
                  opacity: 0.85,
                  whiteSpace: 'nowrap',
                  flexShrink: 1,
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  background: 'rgba(0,0,0,0.15)',
                  borderRadius: 3,
                  padding: '1px 5px',
                  marginLeft: 2,
                }}
              >
                {barReferenceSource ? renderBlk.startDate : formatDateShort(renderBlk.startDate)}{barReferenceSource && renderBlk.startDateSource === 'created_at' ? ' (From created_at)' : ''} → {barReferenceSource ? displayEndDate : formatDateShort(displayEndDate)}{barReferenceSource && renderBlk.endDateSource === 'weeks' ? ' (est.)' : ''}
              </span>
            )}

          </div>
        )}
        {expiryWarning && (
          <span
            className="absolute bottom-1 right-1 z-[8] flex items-center gap-1 rounded px-1.5 py-px shadow-sm"
            title={expiryWarning.title}
            style={{
              background: '#FEF3C7',
              color: '#92400E',
              border: '1px solid rgba(245,158,11,0.42)',
              fontSize: pos.width > 108 ? '8px' : '0',
              fontWeight: 900,
              lineHeight: 1.15,
              maxWidth: Math.max(22, pos.width - 10),
            }}
          >
            <i className="ri-alert-line" style={{ fontSize: '11px', lineHeight: 1 }} />
            {pos.width > 108 && <span className="truncate">{expiryWarning.label}</span>}
          </span>
        )}
        {activeDateDrag && activeDateDrag.deltaDays !== 0 && (
          <span
            className="absolute -top-5 left-1/2 z-[12] -translate-x-1/2 rounded-full bg-kbc-navy px-2 py-0.5 text-[10px] font-extrabold text-white shadow"
            title="Release to save the new module dates"
          >
            {activeDateDrag.deltaDays > 0 ? '+' : ''}{activeDateDrag.deltaDays}d
          </span>
        )}
        {sessionSummary.isFinished && pos.width > 112 && (
          <span
            className="absolute bottom-1 right-1 rounded px-1.5 py-px"
            title="Finished module"
            style={{
              background: 'rgba(255,255,255,0.92)',
              color: '#14532D',
              fontSize: '8px',
              fontWeight: 900,
              lineHeight: 1.15,
              boxShadow: '0 1px 2px rgba(15,23,42,0.18)',
            }}
          >
            Finished
          </span>
        )}
        {coverageMarkers.map(({ item, left }) => (
          <span
            key={`coverage-marker-${blk.id}-${item.sessionNumber}`}
            className="absolute -top-1 flex h-4 min-w-4 -translate-x-1/2 items-center justify-center rounded-full border shadow-sm"
            onMouseEnter={showCoverageTip}
            onMouseMove={moveBadgeTip}
            onMouseLeave={() => setBadgeTip(null)}
            onClick={event => event.stopPropagation()}
            style={{
              left,
              background: item.coverageTutor ? '#DCFCE7' : '#FEF3C7',
              borderColor: item.coverageTutor ? '#34D399' : '#F59E0B',
              color: item.coverageTutor ? '#047857' : '#92400E',
              boxShadow: item.coverageTutor
                ? '0 1px 4px rgba(4,120,87,0.22), 0 0 0 2px rgba(220,252,231,0.85)'
                : '0 1px 4px rgba(146,64,14,0.24), 0 0 0 2px rgba(254,243,199,0.9)',
              zIndex: 8,
            }}
          >
            <i className={item.coverageTutor ? 'ri-shield-check-line' : 'ri-shield-user-line'} style={{ fontSize: '11px', lineHeight: 1 }} />
          </span>
        ))}
        {hasTutorConflict && (
          <span className="absolute top-0.5 right-0.5 flex items-center gap-0.5">
            {hasTutorConflict && (
              <span
                role="button"
                tabIndex={0}
                title="Fix tutor conflict"
                className="flex h-3 w-3 items-center justify-center rounded-sm shadow-sm"
                style={{ background: '#F7A800', color: '#1B2A4A' }}
                onClick={openConflictFix}
                onKeyDown={event => {
                  if (event.key === 'Enter' || event.key === ' ') {
                    openConflictFix(event);
                  }
                }}
                onMouseEnter={event => {
                  event.stopPropagation();
                  showBadgeTip(event, {
                    type: 'tutor',
                    title: 'Tutor conflict',
                    tone: { header: '#F7A800', border: '#F7A800', text: '#92400E' },
                    summary: `${tutorLabel || 'This tutor'} has another session at the same time.`,
                    rows: tutorConflictMarkers.map(marker => `${formatDateShort(marker.date)} - ${marker.modules.join(', ')} - ${marker.groups.join(', ')}`),
                  });
                }}
                onMouseMove={event => {
                  event.stopPropagation();
                  scheduleFloatingTipMove('badge', event.clientX, event.clientY);
                }}
                onMouseLeave={() => setBadgeTip(null)}
              >
                <i className="ri-alert-line" style={{ fontSize: '9px', lineHeight: 1 }} />
              </span>
            )}
          </span>
        )}
      </div>
    );
  };

  return (
    <div ref={ganttContainerRef} className="tp-timeline-canvas relative">
      <div className="tp-timeline-heading">
        <div className="tp-timeline-heading-title">
          <span className={`tp-section-icon ${referenceSource ? 'tp-timeline-icon-lms' : ''}`}><CalendarRange size={19} aria-hidden="true" /></span>
          <div>
            <h3>{mergedSources ? 'Combined programme timeline' : referenceSource ? 'LMS reference timeline' : 'Programme timeline'}</h3>
            <p>{mergedSources ? 'One date axis for Current and LMS modules.' : referenceSource ? 'Module dates adjusted for Monday–Friday holiday weeks.' : 'Explore delivery dates across programmes and cohorts.'}</p>
          </div>
        </div>
        <span className="tp-timeline-hint">{referenceSource ? <LockKeyhole size={14} aria-hidden="true" /> : <Hand size={14} aria-hidden="true" />}{referenceSource ? 'Read only' : 'Drag to explore'}</span>
      </div>
      {/* Zoom controls */}
      <div className="border-b border-slate-100 bg-slate-50/50 px-4 py-2">
        <DateRangeFilter label={dateFilterLabel} value={dates} onChange={value => { setDates(value); setTooltip(null); }} className="max-w-lg" />
        {(dates.from || dates.to) && <p role="status" aria-label={`${dateFilterLabel} filter results`} className="mt-2 text-xs font-semibold text-teal-800">
          Showing {dateResultCounts.shown} of {dateResultCounts.total} modules overlapping the selected dates.
        </p>}
      </div>
      <div
        className="training-plan-gantt-toolbar sticky flex items-center gap-2 border-b border-gray-200 bg-white"
        style={{
          position: 'sticky',
          top: TOP_NAV_H,
          zIndex: 40,
          height: ZOOM_BAR_H,
          minHeight: ZOOM_BAR_H,
          padding: '0 16px',
          boxShadow: '0 12px 24px -22px rgba(15,23,42,0.6)',
        }}
      >
        {showZoomControls && <TimelineZoomControls zoom={zoom} onZoomChange={handleZoomChange} />}
        {!referenceSource && !mergedSources && onMoveModuleDates && (
          <button
            type="button"
            aria-label="Move modules"
            aria-pressed={moduleMovementEnabled}
            disabled={!canManageCohorts}
            title={moduleMovementEnabled ? 'Module movement enabled. Click to lock module dates.' : 'Module dates locked. Click to enable dragging modules.'}
            onClick={() => {
              setModuleMovementEnabled(enabled => !enabled);
              setModuleDateDrag(null);
            }}
            className={`flex h-8 shrink-0 items-center gap-1.5 rounded-lg border px-3 text-xs font-bold transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${moduleMovementEnabled ? 'border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100' : 'border-slate-200 bg-white text-kbc-navy hover:bg-slate-50'}`}
          >
            {moduleMovementEnabled ? <MoveHorizontal size={15} aria-hidden="true" /> : <LockKeyhole size={15} aria-hidden="true" />}
            Move modules: {moduleMovementEnabled ? 'On' : 'Off'}
          </button>
        )}
        {toolbarControls}

        <div className="flex items-center gap-1.5 ml-auto shrink-0">
          {(zoom === 'week' || zoom === 'day') && (
            <button
              onClick={() => {
                setViewWindow(getDefaultViewWindow(zoom, groups, holidays, fitModules));
              }}
              className="px-3 h-8 flex items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 cursor-pointer transition-all text-xs font-bold"
            >
              {zoom === 'week' ? 'This Week' : 'Today'}
            </button>
          )}
            <div className="relative">
              <button
                ref={notificationsButtonRef}
                type="button"
                onClick={() => {
                  updateNotificationsPopupPosition();
                  setClassesOpen(false);
                  setNotificationsOpen(prev => !prev);
                }}
                className={`relative h-8 w-9 flex items-center justify-center rounded-lg border cursor-pointer transition-all text-xs font-bold ${
                  expiringModuleSummaries.length
                    ? 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100'
                    : 'border-slate-200 bg-white text-slate-500 hover:bg-slate-50'
                }`}
                title="Modules ending within 14 days"
                aria-label="Modules ending within 14 days"
              >
                <Bell size={15} fill={expiringModuleSummaries.length ? 'currentColor' : 'none'} aria-hidden="true" />
                {expiringModuleSummaries.length > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-amber-600 px-1 text-[9px] font-extrabold leading-none text-white shadow-sm">
                    {expiringModuleSummaries.length > 99 ? '99+' : expiringModuleSummaries.length}
                  </span>
                )}
              </button>
              {notificationsOpen && typeof document !== 'undefined' && createPortal(
                <div
                  ref={notificationsPopupRef}
                  className="fixed z-[160] flex flex-col overflow-hidden rounded-xl border border-gray-200 bg-white shadow-2xl ring-1 ring-slate-900/5"
                  style={{
                    left: notificationsPopupPosition.left,
                    top: notificationsPopupPosition.top,
                    width: notificationsPopupPosition.width,
                    maxHeight: notificationsPopupPosition.maxHeight,
                  }}
                >
                  <div className="flex items-center justify-between gap-2 border-b border-gray-100 px-3 py-2">
                    <div className="min-w-0">
                      <p className="text-xs font-extrabold text-kbc-navy">Ending Soon</p>
                      <p className="text-[11px] font-semibold text-gray-400">
                        {expiringModuleSummaries.length} module{expiringModuleSummaries.length === 1 ? '' : 's'} ending within 14 days
                      </p>
                    </div>
                    <button type="button" onClick={() => setNotificationsOpen(false)} className="flex h-7 w-7 items-center justify-center rounded-full text-gray-400 hover:bg-gray-100 hover:text-gray-700">
                      <i className="ri-close-line" />
                    </button>
                  </div>
                  <div className="min-h-0 flex-1 overflow-y-auto p-2">
                    {expiringModuleSummaries.length ? (
                      <div className="space-y-1.5">
                        {expiringModuleSummaries.map(item => (
                          <button
                            key={item.key}
                            type="button"
                            onClick={() => navigateToExpiringModule(item)}
                            className="flex w-full items-start gap-2 rounded-lg border border-transparent px-2.5 py-2 text-left transition-all hover:border-amber-100 hover:bg-amber-50/70"
                          >
                            <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: item.color }} />
                            <span className="min-w-0 flex-1">
                              <span className="block truncate text-xs font-extrabold text-gray-800">{item.moduleName}</span>
                              <span className="mt-0.5 block truncate text-[11px] font-semibold text-gray-500">
                                {item.programmeName} / {item.cohortName}
                              </span>
                              <span className="mt-0.5 block truncate text-[10px] font-semibold text-gray-400">
                                {item.className} / {formatDateShort(item.startDate)} to {formatDateShort(item.endDate)}
                              </span>
                            </span>
                            <span
                              title={item.warning.title}
                              className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-extrabold text-amber-800"
                            >
                              {item.warning.daysRemaining === 0 ? 'Today' : `${item.warning.daysRemaining}d`}
                            </span>
                          </button>
                        ))}
                      </div>
                    ) : (
                      <div className="px-3 py-8 text-center">
                        <i className="ri-notification-off-line text-2xl text-gray-300" />
                        <p className="mt-2 text-xs font-semibold text-gray-400">No modules ending in the next 14 days.</p>
                      </div>
                    )}
                  </div>
                </div>,
                document.body,
              )}
            </div>
            <div className="relative">
              <button
                ref={classesButtonRef}
                type="button"
                onClick={() => {
                  updateClassesPopupPosition();
                  setNotificationsOpen(false);
                  setClassesOpen(prev => !prev);
                }}
                className="px-3 h-8 flex items-center gap-1.5 justify-center rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 cursor-pointer transition-all text-xs font-bold"
              >
                {referenceSource ? <Layers3 size={15} aria-hidden="true" /> : <Users size={15} aria-hidden="true" />}
                {referenceSource ? 'Modules' : 'Classes'}
                <span className="rounded-full bg-slate-100 px-1.5 py-px text-[10px] font-extrabold text-slate-500">{classSummaries.length}</span>
              </button>
              {classesOpen && typeof document !== 'undefined' && createPortal(
                <div
                  ref={classesPopupRef}
                  className="fixed z-[160] flex flex-col overflow-hidden rounded-xl border border-gray-200 bg-white shadow-2xl ring-1 ring-slate-900/5"
                  style={{
                    left: classesPopupPosition.left,
                    top: classesPopupPosition.top,
                    width: classesPopupPosition.width,
                    maxHeight: classesPopupPosition.maxHeight,
                  }}
                >
                  <div className="flex items-center justify-between gap-2 border-b border-gray-100 px-3 py-2">
                    <div>
                      <p className="text-xs font-extrabold text-kbc-navy">{referenceSource ? 'Modules' : 'Classes'}</p>
                      <p className="text-[11px] font-semibold text-gray-400">
                        {filteredClassSummaries.length} of {classSummaries.length} {referenceSource ? 'modules' : `class${classSummaries.length === 1 ? '' : 'es'}`}
                      </p>
                    </div>
                    <button type="button" onClick={() => setClassesOpen(false)} className="flex h-7 w-7 items-center justify-center rounded-full text-gray-400 hover:bg-gray-100 hover:text-gray-700">
                      <i className="ri-close-line" />
                    </button>
                  </div>
                  <div className="border-b border-gray-100 px-3 py-2">
                    <div className="flex items-center gap-2 rounded-lg border border-gray-200 bg-white px-2.5 py-1.5 focus-within:border-kbc-navy">
                      <i className="ri-search-line text-sm text-gray-400" />
                      <input
                        value={classSearch}
                        onChange={event => setClassSearch(event.target.value)}
                        placeholder="Search class, cohort, programme, module..."
                        className="min-w-0 flex-1 bg-transparent text-xs font-semibold text-gray-700 outline-none placeholder:text-gray-400"
                      />
                      {classSearch && (
                        <button type="button" onClick={() => setClassSearch('')} className="flex h-5 w-5 items-center justify-center rounded-full text-gray-400 hover:bg-gray-100 hover:text-gray-700">
                          <i className="ri-close-line text-xs" />
                        </button>
                      )}
                    </div>
                  </div>
                  <div className="min-h-0 flex-1 overflow-y-auto px-2 py-1.5">
                    <DateRangeFilter label={`${dateFilterLabel} classes`} value={dates} onChange={setDates} className="border-b border-slate-100 px-1 pb-2" />
                    {classNavigationGroups.active.length ? classNavigationGroups.active.map(programme => {
                      const isProgrammeCollapsed = collapsedClassProgrammes.has(programme.programmeName);
                      return (
                      <div key={programme.programmeName} className="border-b border-gray-100 py-1 last:border-b-0">
                        <div className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1.5 transition-colors hover:bg-slate-50">
                          <button
                            type="button"
                            onClick={() => navigateToProgramme(programme.items)}
                            className="flex min-w-0 flex-1 items-center gap-2 text-left"
                          >
                          <div className="flex min-w-0 items-center gap-2">
                            <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ background: programme.color }} />
                            <div className="min-w-0">
                              <p className="truncate text-xs font-extrabold text-kbc-navy">{programme.programmeName}</p>
                              <p className="text-[10px] font-bold text-gray-400">{programme.items.length} cohort{programme.items.length === 1 ? '' : 's'} · {programme.moduleCount} active module{programme.moduleCount === 1 ? '' : 's'}</p>
                            </div>
                          </div>
                          </button>
                          <div className="flex shrink-0 items-center gap-1">
                            {programme.expiryWarningCount > 0 && <span title="Modules ending within 14 days" className="rounded-full bg-amber-50 px-1.5 py-px text-[9px] font-extrabold text-amber-700">{programme.expiryWarningCount} Due</span>}
                            {programme.issueCount > 0 && <span className="rounded-full bg-amber-50 px-1.5 py-px text-[9px] font-extrabold text-amber-700">{programme.issueCount}</span>}
                            <button
                              type="button"
                              onClick={() => toggleClassProgramme(programme.programmeName)}
                              title={isProgrammeCollapsed ? 'Show programme cohorts' : 'Hide programme cohorts'}
                              className="flex h-6 w-6 items-center justify-center rounded-md text-gray-400 hover:bg-white hover:text-kbc-navy"
                            >
                              <i className={isProgrammeCollapsed ? 'ri-arrow-down-s-line text-sm' : 'ri-arrow-up-s-line text-sm'} />
                            </button>
                          </div>
                        </div>
                        {!isProgrammeCollapsed && (
                        <div className="ml-3 space-y-1 border-l border-slate-200 py-1 pl-3">
                          {programme.items.map(item => {
                            const sortedModules = [...item.moduleBreakdown].sort((a, b) =>
                              Number(Boolean(b.expiryWarning)) - Number(Boolean(a.expiryWarning)) ||
                              b.clashCount - a.clashCount ||
                              Number(a.isFinished) - Number(b.isFinished) ||
                              a.label.localeCompare(b.label)
                            );
                            const visibleModules = sortedModules.slice(0, 4);
                            const isSelectedClass = lastClassSelection?.classKey === item.key && !lastClassSelection.moduleKey;
                            return (
                              <div
                                key={item.key}
                                data-class-selection-active={isSelectedClass ? 'true' : undefined}
                                className={`rounded-lg px-2 py-1.5 transition-all ${isSelectedClass ? 'bg-blue-50 ring-1 ring-kbc-navy/20' : 'hover:bg-slate-50'}`}
                              >
                                <div className="flex items-start justify-between gap-2">
                                  <button type="button" onClick={() => navigateToClass(item)} className="min-w-0 flex-1 text-left">
                                    <p className="truncate text-xs font-extrabold text-gray-800 hover:text-kbc-navy">{item.className}</p>
                                    <p className="mt-0.5 truncate text-[11px] font-semibold text-gray-400">{item.cohortName}</p>
                                    {item.dateRange && <p className="mt-0.5 text-[10px] font-semibold text-gray-400">{item.dateRange}</p>}
                                    {isSelectedClass && <p className="mt-1 text-[9px] font-extrabold uppercase tracking-wide text-kbc-navy">Last selected</p>}
                                  </button>
                                  <div className="flex shrink-0 flex-wrap justify-end gap-0.5">
                                    {item.expiryWarningCount > 0 && <span title="Modules ending within 14 days" className="rounded-full bg-amber-50 px-1.5 py-px text-[9px] font-extrabold text-amber-700">{item.expiryWarningCount} Due</span>}
                                    {item.holidayClashCount > 0 && <span title="Holiday clashes: sessions blocked by holiday weeks" className="rounded-full bg-red-50 px-1.5 py-px text-[9px] font-extrabold text-red-700">{item.holidayClashCount} H</span>}
                                    {item.replacementClashCount > 0 && <span title="Replacement clashes: replacement sessions also hit a holiday week" className="rounded-full bg-orange-50 px-1.5 py-px text-[9px] font-extrabold text-orange-700">{item.replacementClashCount} R</span>}
                                    {item.tutorConflictCount > 0 && <span title="Tutor conflicts: same tutor booked at the same time" className="rounded-full bg-violet-50 px-1.5 py-px text-[9px] font-extrabold text-violet-700">{item.tutorConflictCount} T</span>}
                                    <span title="Modules in this class" className="rounded-full bg-slate-100 px-1.5 py-px text-[9px] font-extrabold text-slate-600">{item.moduleCount} M</span>
                                  </div>
                                </div>
                                {visibleModules.length > 0 && (
                                  <div className="ml-2 mt-1 space-y-0.5 border-l border-dashed border-slate-200 pl-2">
                                    {visibleModules.map((moduleItem, index) => {
                                      const moduleKey = `${moduleItem.label}|${moduleItem.targetDate}|${index}`;
                                      const isSelectedModule = lastClassSelection?.classKey === item.key && lastClassSelection.moduleKey === moduleKey;
                                      return (
                                        <button
                                          key={`${item.key}-${moduleItem.label}-${index}`}
                                          data-class-selection-active={isSelectedModule ? 'true' : undefined}
                                          type="button"
                                          onClick={() => navigateToClass(item, moduleItem.targetDate, moduleKey, moduleItem.blockId)}
                                          className={`flex w-full items-center justify-between gap-2 rounded-md px-2 py-1 text-left transition-all hover:bg-slate-50 ${isSelectedModule ? 'bg-kbc-navy/10 ring-1 ring-kbc-navy/20' : ''}`}
                                        >
                                          <div className="min-w-0">
                                            <p className="truncate text-[11px] font-extrabold text-gray-700">{moduleItem.label}</p>
                                            {moduleItem.dateRange && <p className="truncate text-[10px] font-semibold text-gray-400">{moduleItem.dateRange}</p>}
                                            {isSelectedModule && <p className="text-[9px] font-extrabold uppercase tracking-wide text-kbc-navy">Last selected</p>}
                                          </div>
                                          <div className="flex shrink-0 items-center gap-1">
                                            {moduleItem.expiryWarning && <span title={moduleItem.expiryWarning.title} className="rounded-full bg-amber-100 px-1.5 py-px text-[9px] font-extrabold text-amber-800">{moduleItem.expiryWarning.daysRemaining === 0 ? 'Today' : `${moduleItem.expiryWarning.daysRemaining}d`}</span>}
                                            {moduleItem.holidayClashCount > 0 && <span title="Holiday clashes: sessions blocked by holiday weeks" className="rounded-full bg-red-100 px-1.5 py-px text-[9px] font-extrabold text-red-700">{moduleItem.holidayClashCount}H</span>}
                                            {moduleItem.replacementClashCount > 0 && <span title="Replacement clashes: replacement sessions also hit a holiday week" className="rounded-full bg-orange-100 px-1.5 py-px text-[9px] font-extrabold text-orange-700">{moduleItem.replacementClashCount}R</span>}
                                            {moduleItem.tutorConflictCount > 0 && <span title="Tutor conflicts: same tutor booked at the same time" className="rounded-full bg-violet-100 px-1.5 py-px text-[9px] font-extrabold text-violet-700">{moduleItem.tutorConflictCount}T</span>}
                                            {moduleItem.isFinished && <span title="Finished module: all planned sessions have been delivered" className="rounded-full bg-emerald-50 px-1.5 py-px text-[9px] font-extrabold text-emerald-700">Finished</span>}
                                            <i className="ri-arrow-right-s-line text-sm text-gray-400" />
                                          </div>
                                        </button>
                                      );
                                    })}
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                        )}
                      </div>
                    );}) : (
                      <p className="px-3 py-6 text-center text-xs font-semibold text-gray-400">No active matching classes.</p>
                    )}

                    {classNavigationGroups.completed.length > 0 && !classSearch && (
                      <div className="mt-2 rounded-xl border border-gray-100 bg-gray-50">
                        <button
                          type="button"
                          onClick={() => setShowCompletedClasses(prev => !prev)}
                          className="flex w-full items-center justify-between px-3 py-2 text-left text-xs font-extrabold text-gray-500"
                        >
                          <span>Completed classes</span>
                          <span className="flex items-center gap-1">
                            {classNavigationGroups.completed.length}
                            <i className={showCompletedClasses ? 'ri-arrow-up-s-line' : 'ri-arrow-down-s-line'} />
                          </span>
                        </button>
                        {showCompletedClasses && (
                          <div className="space-y-1 border-t border-gray-100 p-2">
                            {classNavigationGroups.completed.map(item => (
                              <button
                                key={`completed-${item.key}`}
                                type="button"
                                onClick={() => navigateToClass(item)}
                                className="flex w-full items-center justify-between rounded-lg bg-white px-2.5 py-2 text-left hover:bg-slate-50"
                              >
                                <div className="min-w-0">
                                  <p className="truncate text-[11px] font-extrabold text-gray-600">{item.className}</p>
                                  <p className="truncate text-[10px] font-semibold text-gray-400">{item.programmeName} - {item.cohortName}</p>
                                </div>
                                <span title="Finished class: all modules are complete and no active issues remain" className="rounded-full bg-emerald-50 px-2 py-px text-[9px] font-extrabold text-emerald-700">Finished</span>
                              </button>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>,
                document.body,
              )}
            </div>
          {onExportExcel && (
            <button
              type="button"
              onClick={onExportExcel}
              disabled={exportExcelDisabled}
              className="px-3 h-8 flex items-center gap-1.5 justify-center rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100 cursor-pointer disabled:cursor-not-allowed disabled:opacity-50 transition-all text-xs font-bold"
              title={referenceSource ? 'Export the captured LMS records as Excel' : 'Export the full training plan table as Excel'}
            >
              <FileSpreadsheet size={15} aria-hidden="true" />
              Export
            </button>
          )}
          {(zoom === 'week' || zoom === 'day') && (
            <>
            <button
              onClick={() => {
                const days = zoom === 'week' ? 7 : 14;
                setViewWindow(prev => (
                  zoom === 'week'
                    ? getNormalizedWeekWindow(shiftDateByDays(prev.start, -7))
                    : { start: shiftDateByDays(prev.start, -days), end: shiftDateByDays(prev.end, -days) }
                ));
              }}
              aria-label="Previous date range"
              className="w-8 h-8 flex items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 hover:bg-slate-50 cursor-pointer transition-all">
              <ChevronLeft size={16} aria-hidden="true" />
            </button>
            <span className="text-xs text-slate-500 font-bold px-2 whitespace-nowrap">
              {effectiveViewWindow.start.toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })}
              {' – '}
              {effectiveViewWindow.end.toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })}
            </span>
            <button
              onClick={() => {
                const days = zoom === 'week' ? 7 : 14;
                setViewWindow(prev => (
                  zoom === 'week'
                    ? getNormalizedWeekWindow(shiftDateByDays(prev.start, 7))
                    : { start: shiftDateByDays(prev.start, days), end: shiftDateByDays(prev.end, days) }
                ));
              }}
              aria-label="Next date range"
              className="w-8 h-8 flex items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-500 hover:bg-slate-50 cursor-pointer transition-all">
              <ChevronRight size={16} aria-hidden="true" />
            </button>
            </>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-3 text-xs font-semibold text-slate-400">
          <span className="flex items-center gap-1"><span className="inline-block h-5 shrink-0 rounded-full" style={{ width: 5, backgroundImage: 'repeating-linear-gradient(to bottom, #F7A800 0 8px, transparent 8px 12px)', boxShadow: '0 0 0 2px rgba(255,255,255,0.95), 0 0 0 3px rgba(247,168,0,0.35)' }} />Now</span>
          {referenceSource && <span className="flex items-center gap-1 text-violet-700"><span className="inline-block h-3 w-3 rounded-sm bg-violet-500" />Holiday week</span>}
          {referenceSource && <span className="flex items-center gap-1 text-violet-800"><span className="inline-block h-4 w-1 rounded-sm bg-violet-700" />Holiday day</span>}
          {referenceSource
            ? <span className="rounded bg-teal-100 px-2 py-1 font-bold text-teal-900">LMS · Read only</span>
            : <span className="flex items-center gap-1"><span className="inline-block shrink-0 rounded-sm" style={{ width: 12, height: 10, background: '#DBEAFE' }} />Workshop</span>}
        </div>
      </div>

      {beforeTimeline && <div className="border-b border-gray-200 bg-slate-50/50 p-3">{beforeTimeline}</div>}

      <div
        className="sticky overflow-hidden"
        style={{
          top: TOP_NAV_H + ZOOM_BAR_H,
          zIndex: 39,
          background: '#FFFFFF',
          boxShadow: '0 8px 14px -14px rgba(15,23,42,0.45)',
        }}
      >
        <div
          ref={headerTrackRef}
          style={{
            width: totalWidth + leftW,
            transform: 'translate3d(0, 0, 0)',
            willChange: 'transform',
          }}
        >
          {renderHeaders()}
        </div>
      </div>

      {/* Scrollable gantt */}
      <div
        ref={scrollRef}
        className="training-plan-gantt-scroll"
        onScroll={handleTimelineScroll}
        onPointerDown={handleTimelinePointerDown}
        onPointerMove={handleTimelinePointerMove}
        onPointerUp={endTimelinePan}
        onPointerCancel={endTimelinePan}
      >
        <div style={{ width: totalWidth + leftW }}>
        <div ref={timelineSurfaceRef} className="relative" style={{ width: totalWidth + leftW }}>
          {/* Full-height holiday bands — start below headers, span all rows */}
          {holidayPositions.map(({ h, pos }) => pos && (
            <div
              key={`band-${h.id}`}
              data-holiday-id={h.id}
              data-holiday-start={h.startDate}
              data-holiday-end={h.endDate}
              className="absolute bottom-0"
              style={{
                top: 0,
                left: leftW + pos.left,
                width: Math.max(pos.width, 4),
                background: h.color,
                opacity: 0.5,
                zIndex: 2,
                cursor: 'default',
              }}
              onMouseEnter={e => setHolidayTip({ h, x: e.clientX, y: e.clientY })}
              onMouseMove={e => scheduleFloatingTipMove('holiday', e.clientX, e.clientY)}
              onMouseLeave={() => setHolidayTip(null)}
            />
          ))}

          {holidayDayPositions.map(({ h, day, pos }) => pos && (
            <button type="button" key={`${h.id}:${day.id}`}
              data-holiday-day={day.startDate}
              aria-label={`Holiday: ${day.label}. ${holidayDateLabel(day.startDate)}${day.endDate !== day.startDate ? ` to ${holidayDateLabel(day.endDate)}` : ''}. Holiday week: ${holidayDateLabel(h.startDate)} to ${holidayDateLabel(h.endDate)}.`}
              className="absolute bottom-0 border-0 bg-violet-700 p-0 outline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-violet-900"
              style={{ top: 0, left: leftW + pos.left, width: Math.max(pos.width, 4), opacity: 0.8, zIndex: 3 }}
              onMouseEnter={e => setHolidayTip({ h, x: e.clientX, y: e.clientY })}
              onMouseMove={e => scheduleFloatingTipMove('holiday', e.clientX, e.clientY)}
              onMouseLeave={e => { if (document.activeElement !== e.currentTarget) setHolidayTip(null); }}
              onFocus={e => { const bounds = e.currentTarget.getBoundingClientRect(); setHolidayTip({ h, x: bounds.left, y: Math.max(80, bounds.top) }); }}
              onClick={e => { e.stopPropagation(); setHolidayTip({ h, x: e.clientX, y: e.clientY }); }}
              onBlur={() => setHolidayTip(null)}
              onKeyDown={e => { if (e.key === 'Escape') { e.stopPropagation(); setHolidayTip(null); e.currentTarget.blur(); } }}
            />
          ))}

          {isZoomedGrid && (
            <div
              className="absolute bottom-0 pointer-events-none"
              style={{
                left: leftW,
                right: 0,
                top: 0,
                ...getTimelineSurfaceStyle('#FFFFFF'),
              }}
            />
          )}

          {crossRowTutorConnectors.map(connector => (
            <div
              key={connector.key}
              className="absolute pointer-events-none"
              style={{
                left: connector.x,
                top: connector.top,
                height: Math.max(1, connector.bottom - connector.top),
                transform: 'translateX(-50%)',
                zIndex: 19,
              }}
            >
              <div
                className="h-full"
                style={{
                  borderLeft: `1.5px dashed ${connector.color}`,
                  opacity: 0.5,
                  mixBlendMode: 'multiply',
                }}
              />
              {connector.points.map((point, pointIndex) => (
                <span
                  key={`${connector.key}-${point.entry.moduleName}-${pointIndex}`}
                  className="pointer-events-auto absolute left-1/2 flex h-4 w-4 cursor-pointer items-center justify-center rounded-full border-[3px] border-white shadow"
                  style={{
                    top: point.y - connector.top,
                    transform: 'translate(-50%, -50%)',
                    background: connector.color,
                    boxShadow: `0 0 0 1px rgba(15,23,42,0.45), 0 0 0 4px ${connector.color}33`,
                  }}
                  onMouseEnter={event => {
                    event.stopPropagation();
                    setTooltip(null);
                    setClashTip(null);
                    setBadgeTip(null);
                    setExtensionTip(null);
                    setTutorConflictTip({
                      labels: connector.labels,
                      entries: connector.entries,
                      activeIndex: pointIndex,
                      tutor: connector.tutor,
                      date: connector.date,
                      color: connector.color,
                      x: event.clientX,
                      y: event.clientY,
                    });
                  }}
                  onMouseMove={event => {
                    event.stopPropagation();
                    scheduleFloatingTipMove('tutorConflict', event.clientX, event.clientY);
                  }}
                  onMouseLeave={event => {
                    event.stopPropagation();
                    setTutorConflictTip(null);
                  }}
                />
              ))}
            </div>
          ))}

          {groups.map((grp, gi) => {
            const isCollapsed = collapsedGroups.has(grp.id);
            const isGroupDragOver = dragOver?.type === 'group' && dragOver.groupIdx === gi;
            const isFocusedProgramme = focusedTimelineTarget?.groupIdx === gi && !focusedTimelineTarget.rowKey;
            const programmeMetrics = virtualProgrammeMetrics[gi];
            const programmeSources = Array.from(new Set(grp.rows.map(row => row.planSource ?? 'Current')));
            return (
            <div
              key={grp.id}
              data-programme-target={gi}
              className="relative"
              onDragOver={canManageCohorts ? (e) => { if (dragItem.current?.type === 'group') handleDragOver(e, { type: 'group', groupIdx: gi }); } : undefined}
              onDragLeave={canManageCohorts ? handleDragLeave : undefined}
              onDrop={canManageCohorts ? (e) => handleGroupDrop(e, gi) : undefined}
              style={{
                ...(isGroupDragOver ? { outline: `2px dashed ${grp.color}`, outlineOffset: '-2px' } : {}),
                ...(isFocusedProgramme ? { boxShadow: 'inset 0 0 0 3px #DC2626, 0 0 0 2px rgba(220,38,38,0.12)' } : {}),
              }}
            >
              {/* ── Programme group header row ────────────────────────── */}
              <div className={`flex ${mergedSources ? 'tp-merged-programme-heading' : ''}`} style={{ height: PROGRAMME_HEADER_H, borderBottom: 'none', borderTop: 'none' }}>
                <div
                  className="shrink-0 px-3.5 py-2.5"
                  style={{
                    width: leftW,
                    background: mergedSources ? '#1B2A4A' : grp.color,
                    ...(mergedSources ? { borderLeft: `4px solid ${grp.color}` } : {}),
                    position: 'sticky',
                    left: 0,
                    zIndex: 20,
                    cursor: canManageCohorts ? 'grab' : undefined,
                    boxShadow: isFocusedProgramme ? 'inset 0 0 0 2px #fff, inset 0 0 0 4px #DC2626' : undefined,
                  }}
                  draggable={canManageCohorts}
                  onDragStart={canManageCohorts ? (e) => handleGroupDragStart(e, gi) : undefined}
                  onDragEnd={handleDragEnd}
                >
                  <div style={mergedSources ? { width: sourceLabelW - 32 } : undefined}>
                  <div className="flex items-center justify-between gap-1">
                    {canManageCohorts && (
                      <span
                        className="w-5 h-5 flex items-center justify-center rounded shrink-0 cursor-grab active:cursor-grabbing"
                        title="Drag programme to reorder"
                        aria-hidden="true"
                        style={{ background: 'rgba(255,255,255,0.18)', color: '#fff' }}
                      >
                        <i className="ri-draggable" style={{ fontSize: '12px' }} />
                      </span>
                    )}
                    <p
                      className="leading-tight text-white font-extrabold whitespace-nowrap overflow-hidden text-ellipsis flex-1"
                      style={{ fontSize: mergedSources ? '13px' : '11px' }}
                      title={grp.name.replace('\n', ' ')}
                    >
                      {grp.name.replace('\n', ' ')}
                    </p>
                    <button
                      onClick={() => toggleGroupCollapse(grp.id)}
                      aria-expanded={!isCollapsed}
                      title={isCollapsed ? 'Expand programme' : 'Collapse programme'}
                      className="w-5 h-5 flex items-center justify-center rounded shrink-0 cursor-pointer transition-all hover:scale-110"
                      style={{ background: 'rgba(255,255,255,0.18)', color: '#fff' }}
                    >
                      <i className={isCollapsed ? 'ri-arrow-down-s-line' : 'ri-arrow-up-s-line'} style={{ fontSize: '11px' }} />
                    </button>
                  </div>
                  <div className={`mt-2.5 flex items-center justify-between gap-2.5 min-w-0 ${mergedSources ? 'tp-merged-programme-sources' : ''}`}>
                    <div className="flex items-center gap-2 min-w-0">
                      <div className="w-6 h-6 rounded flex items-center justify-center shrink-0" style={{ background: 'rgba(255,255,255,0.18)' }}>
                        <i className="ri-book-open-line text-white" style={{ fontSize: '11px' }} />
                      </div>
                      <p className={mergedSources ? 'min-w-0 font-bold text-white' : 'text-white/50 min-w-0'} style={{ fontSize: mergedSources ? '10px' : '8.5px' }}>
                        {mergedSources ? `${programmeSources.length ? programmeSources.join(' + ') : 'Current'} Training Plan${programmeSources.length > 1 ? 's' : ''}` : referenceSource ? `${new Set(grp.rows.flatMap(row => row.blks.map(block => block.moduleCatalogueId))).size} LMS modules` : `${grp.rows.length} cohort${grp.rows.length !== 1 ? 's' : ''}`}
                      </p>
                      {!referenceSource && !mergedSources && onViewCohortLearners && cohortLearners && grp.rows.length > 0 && (() => {
                        const learnerIds = new Set(grp.rows.flatMap(row => cohortLearners.get(row.id)?.learnerIds || []));
                        const programmeName = grp.name.replace('\n', ' ');
                        const label = `${learnerIds.size} learner${learnerIds.size === 1 ? '' : 's'} across ${grp.rows.length} cohort${grp.rows.length === 1 ? '' : 's'}. Click to see them by cohort.`;
                        return (
                          <button
                            type="button"
                            title={label}
                            aria-label={label}
                            data-testid="programme-learner-count"
                            onClick={() => onViewCohortLearners({
                              programmeName,
                              cohorts: grp.rows.map(row => ({ id: row.id, label: row.label })),
                            })}
                            className="flex shrink-0 items-center gap-1 rounded px-1.5 text-white transition-colors hover:bg-white/25"
                            style={{ background: 'rgba(255,255,255,0.18)', fontSize: '9.5px', fontWeight: 800, lineHeight: '18px' }}
                          >
                            <i className="ri-group-line" aria-hidden="true" style={{ fontSize: '10px' }} />
                            {learnerIds.size}
                          </button>
                        );
                      })()}
                    </div>
                    {canManageAny && (
                      <div className="flex items-center gap-1 shrink-0">
                        {canManageCohorts && onEditProgram && <button onClick={() => onEditProgram(grp.id)} title={`Edit ${grp.name.replace('\n', ' ')}`}
                          className="w-6 h-6 flex items-center justify-center rounded cursor-pointer transition-all hover:scale-110"
                          style={{ background: 'rgba(255,255,255,0.18)', color: '#fff' }}>
                          <i className="ri-edit-line" style={{ fontSize: '9px' }} />
                        </button>}
                        {canAddCohorts && onCloneProgram && <button onClick={() => onCloneProgram(grp.id)} title={`Clone ${grp.name.replace('\n', ' ')}`}
                          className="w-6 h-6 flex items-center justify-center rounded cursor-pointer transition-all hover:scale-110"
                          style={{ background: 'rgba(255,255,255,0.18)', color: '#fff' }}>
                          <i className="ri-file-copy-line" style={{ fontSize: '9px' }} />
                        </button>}
                        {canDeleteCohorts && onDeleteProgram && <button onClick={() => void onDeleteProgram(grp.id)} title={`Delete ${grp.name.replace('\n', ' ')}`}
                          className="w-6 h-6 flex items-center justify-center rounded cursor-pointer transition-all hover:scale-110"
                          style={{ background: 'rgba(255,255,255,0.18)', color: '#fff' }}>
                          <i className="ri-delete-bin-line" style={{ fontSize: '9px' }} />
                        </button>}
                        {canAddCohorts && <button onClick={() => onAddRow(gi)} title={`Add cohort to ${grp.name.replace('\n', ' ')}`}
                          className="w-6 h-6 flex items-center justify-center rounded cursor-pointer transition-all hover:scale-110"
                          style={{ background: 'rgba(255,255,255,0.22)', color: '#fff' }}>
                          <i className="ri-add-line" style={{ fontSize: '9px' }} />
                        </button>}
                      </div>
                    )}
                  </div>
                  </div>
                </div>
                <div className="flex-1 relative" style={{ background: 'transparent' }}>
                  {nowPos && (
                    <div data-timeline-now={todayKey} className="absolute inset-y-0 pointer-events-none"
                      style={{ left: nowPos.left, zIndex: NOW_LINE_Z_INDEX, ...NOW_LINE_STYLE }} />
                  )}
                </div>
              </div>

              {/* ── Cohort rows ──────────────────────────────────────── */}
              {!isCollapsed && grp.rows.map((row, ri) => {
                const rowMetrics = programmeMetrics?.rows[ri];
                const pairedRowIndex = rowMetrics?.pairedRowIndex ?? -1;
                if (pairedRowIndex >= 0 && row.planSource === 'LMS') return null;
                const rowColor = mergedSources && row.planSource ? (row.planSource === 'LMS' ? '#115E59' : '#1B2A4A') : row.color || grp.color;
                const tunnelBg = `${rowColor}${mergedSources ? '04' : '0D'}`;
                const rowTargetKey = `${gi}-${ri}`;
                const rowHolidays = rowMetrics?.rowHolidays || [];
                const ganttRows = rowMetrics?.ganttRows || [];
                const totalModuleH = rowMetrics?.totalModuleH || 0;
                const rowHeightPx = rowMetrics?.height || (cohortHeaderHeight + (totalModuleH || MODULE_H));
                const isCohortDragOver = dragOver?.type === 'cohort' && dragOver.groupIdx === gi && dragOver.rowIdx === ri;
                const isFocusedCohort = focusedTimelineTarget?.rowKey === rowTargetKey && !focusedTimelineTarget.blockId;
                const isFocusedRow = focusedTimelineTarget?.rowKey === rowTargetKey || pendingTimelineNavigation?.rowKey === rowTargetKey;
                const isRowInVirtualWindow = rowMetrics
                  ? rowMetrics.bottom >= virtualViewport.top && rowMetrics.top <= virtualViewport.bottom
                  : true;
                if (!isRowInVirtualWindow && !isFocusedRow && !isCohortDragOver) {
                  return (
                    <div
                      key={row.id}
                      data-row-target={rowTargetKey}
                      data-virtual-placeholder="true"
                      style={{
                        height: rowHeightPx,
                        borderTop: `1px solid ${rowColor}${emphasizeCohortBounds ? '18' : '0F'}`,
                        background: `${grp.color}08`,
                      }}
                    />
                  );
                }
                if (pairedRowIndex >= 0) {
                  const pairedRow = grp.rows[pairedRowIndex];
                  const sources = [
                    { sourceRow: row, rowIndex: ri, color: '#1B2A4A' },
                    { sourceRow: pairedRow, rowIndex: pairedRowIndex, color: '#115E59' },
                  ];
                  if ((dates.from || dates.to) && !sources.some(({ sourceRow }) => sourceRow.blks.some(blk => matchesDateRange(blk.startDate,
                    blk.source === 'LMS' ? blk.endDate : getHolidayPlan(blk, rowHolidays).effectiveEndDate || blk.endDate, dates.from, dates.to)))) return null;
                  const positions = sources.flatMap(({ sourceRow }) => sourceRow.blks.flatMap(blk => {
                    const endDate = blk.source === 'LMS' ? blk.endDate : getHolidayPlan(blk, rowHolidays).effectiveEndDate || blk.endDate;
                    const pos = getBlockPosition(blk.startDate, endDate, cols);
                    return pos ? [pos] : [];
                  }));
                  const cardLeft = positions.length ? Math.min(...positions.map(pos => pos.left)) : 0;
                  const cardRight = positions.length ? Math.max(...positions.map(pos => pos.left + pos.width)) : cardLeft + 220;
                  const cardWidth = Math.min(totalWidth - cardLeft, Math.max(220, cardRight - cardLeft));
                  const cardMeta = resolveBlockMeta(row.blks[0], customModules);
                  return <div key={row.id} data-row-target={rowTargetKey} className="flex relative border-t border-slate-200" style={{ height: MERGED_MODULE_H * 2 }}>
                    <div className="shrink-0 border-r border-slate-200 bg-white" style={{ width: leftW, position: 'sticky', left: 0, zIndex: 20 }}>
                      {sources.map(({ sourceRow, color }) => <div key={sourceRow.id} className="flex border-b border-slate-100" style={{ height: MERGED_MODULE_H }}>
                        <div className="flex min-w-0 shrink-0 flex-col justify-center gap-0.5 px-3" style={{ width: sourceLabelW, borderLeft: `3px solid ${color}` }}>
                        <span className="text-[8px] font-extrabold" style={{ color }}>{sourceRow.planSource} Training Plan</span>
                        <span className="truncate text-[10px] font-semibold text-slate-700" title={sourceRow.label}>{sourceRow.label}<span className="font-normal text-slate-500"> · {sourceRow.blks[0]?.groupName || sourceRow.mergeMatch?.moduleName}</span></span>
                        </div>
                      </div>)}
                    </div>
                    <div className="relative flex-1 overflow-hidden bg-teal-50/30">
                      {zoom !== 'day' && <div className="pointer-events-none absolute inset-0 flex">
                        {cols.map((column, index) => <div key={column.key} className="shrink-0 border-r" style={{ width: column.widthPx, ...getGridColumnStyle(column, index) }} />)}
                      </div>}
                      <div data-merged-module-card={row.mergeMatch!.id} aria-label={row.mergeMatch!.label}
                        className="absolute z-10 overflow-hidden rounded-lg border border-slate-900/15 shadow-sm"
                        style={{ left: cardLeft, width: cardWidth, top: 4, height: MERGED_MODULE_H * 2 - 8, background: cardMeta.bg }}>
                        {sources.map(({ sourceRow, rowIndex }, index) => {
                          const blk = sourceRow.blks[0];
                          const name = sourceRow.mergeMatch!.moduleName;
                          const cardLabel = getMergedCardLabel(name, blk?.tutor || sourceRow.mergeMatch?.tutorName || '');
                          const sessionCount = blk?.source === 'LMS' ? blk.lmsSessionCount : blk?.sessions;
                          const endDate = blk && (blk.source === 'LMS' ? blk.endDate : getHolidayPlan(blk, rowHolidays).effectiveEndDate || blk.endDate);
                          return <div key={sourceRow.id} data-plan-source={sourceRow.planSource}
                            data-manual-match-id={row.mergeMatch!.method === 'manual' ? row.mergeMatch!.id : undefined}
                            data-merge-match-id={row.mergeMatch!.id} data-merge-match-method={row.mergeMatch!.method}
                            style={{ height: '50%' }}>
                            <button type="button" disabled={!blk} data-timeline-block-id={blk?.id} data-source={sourceRow.planSource}
                              data-start-date={blk?.startDate} data-end-date={endDate}
                              aria-label={`View ${sourceRow.planSource} module details: ${name}`}
                              title={blk?.source === 'LMS' ? `LMS: ${name}. Start: ${blk.startDate}. End: ${blk.endDate}. Source module ID: ${blk.moduleCatalogueId}. Tutor: ${blk.tutor || 'Not assigned'}.` : `Current: ${name}`}
                              className="flex h-full w-full cursor-pointer flex-col justify-center gap-0.5 px-2.5 text-left transition-[filter] hover:brightness-110 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-white disabled:cursor-default"
                              style={{ color: cardMeta.tx, backgroundColor: cardMeta.bg,
                                backgroundImage: index ? 'linear-gradient(rgba(15,23,42,0.08), rgba(15,23,42,0.08))' : undefined,
                                boxShadow: index ? 'inset 0 1px 0 rgba(255,255,255,0.65)' : undefined }}
                              onClick={() => {
                                if (!blk) return;
                                setTooltip(null);
                                onViewMonthlyBreakdown?.(gi, rowIndex, blk.id);
                              }}>
                              <span className="flex w-full items-center gap-2">
                                <span className="tp-merged-card-title min-w-0 flex-1 truncate font-extrabold" title={cardLabel}>{cardLabel}</span>
                                <span className="tp-merged-card-sessions shrink-0 rounded bg-white/20 px-1.5 py-0.5 font-bold tabular-nums"
                                  title={sessionCount == null ? 'LMS session count is unavailable.' : 'Total planned sessions'}>
                                  {sessionCount == null ? 'Sessions: N/A' : `${sessionCount} ${sessionCount === 1 ? 'session' : 'sessions'}`}
                                </span>
                              </span>
                              <MergedTutorDates tutor={blk
                                ? sourceRow.planSource === 'Current' ? tutorDisplayName(blk, tutorProfiles) : blk.tutor
                                : sourceRow.mergeMatch?.tutorName || ''}
                                startDate={blk?.startDate || sourceRow.mergeMatch?.startDate}
                                endDate={endDate || sourceRow.mergeMatch?.endDate} startDateSource={blk?.startDateSource} />
                            </button>
                          </div>;
                        })}
                      </div>
                      {nowPos && <div className="pointer-events-none absolute inset-y-0" style={{ left: nowPos.left, zIndex: NOW_LINE_Z_INDEX, ...NOW_LINE_STYLE }} />}
                    </div>
                  </div>;
                }
                const barPad = 5;
                const moduleLayouts = (() => {
                  const layouts: { blk: ModuleBlock; top: number; height: number; centerY: number }[] = [];
                  let offsetY = 0;
                  for (const ganttRow of ganttRows) {
                    const h = rowHeight(ganttRow);
                    for (const { blk, lane } of ganttRow.lanes) {
                      const laneH = LANE_H;
                      const laneTop = offsetY + lane * LANE_H;
                      const top = laneTop + barPad;
                      const height = laneH - barPad * 2;
                      layouts.push({ blk, top, height, centerY: top + height / 2 });
                    }
                    offsetY += h;
                  }
                  return layouts;
                })();
                const moduleLayoutById = new Map(moduleLayouts.map(layout => [layout.blk.id, layout]));
                const tutorConflictConnectors = (() => {
                  const tutorSessions: { blk: ModuleBlock; date: string; startTime: string; endTime: string; tutor: string }[] = [];
                  row.blks.forEach(blk => {
                    const plan = getHolidayPlan(blk, rowHolidays);
                    const sessionSummary = getCurrentSessionSummary(blk, customModules, catalogModules, rowHolidays, plan);
                    if (sessionSummary.isFinished) return;
                    const tutors = splitPeople(blk.tutor || '').map(tutor => tutor.toLowerCase());
                    if (!tutors.length) return;
                    plan.sessions.filter(session => !session.isClash).forEach(session => {
                      const startTime = blk.sessionStartTime || '09:00';
                      const endTime = blk.sessionEndTime || '11:00';
                      if (hasSessionEnded(session.date, endTime, new Date())) return;
                      tutors.forEach(tutor => {
                        tutorSessions.push({ blk, date: session.date, startTime, endTime, tutor });
                      });
                    });
                  });

                  const connectors: {
                    key: string;
                    x: number;
                    top: number;
                    bottom: number;
                    labels: string[];
                    date: string;
                    tutor: string;
                    color: string;
                    points: { y: number; entry: TutorConflictEntry }[];
                    entries: TutorConflictEntry[];
                  }[] = [];
                  const seenConnectors = new Set<string>();

                  forEachOverlappingTutorSessionPair(tutorSessions, (a, b) => {
                    if (a.blk.id === b.blk.id) return;
                    const [firstId, secondId] = [a.blk.id, b.blk.id].sort();
                    const connectorKey = `${a.tutor}|${firstId}|${secondId}`;
                    if (seenConnectors.has(connectorKey)) return;
                    seenConnectors.add(connectorKey);
                    const datePos = getBlockPosition(a.date, a.date, cols);
                    if (!datePos) return;
                    const points = [a, b]
                      .map(entry => {
                        const layout = moduleLayoutById.get(entry.blk.id);
                        const moduleName = getBlockDisplayName(entry.blk, customModules);
                        return layout ? {
                          y: layout.centerY,
                          entry: {
                            moduleName,
                            moduleColor: resolveBlockMeta(entry.blk, customModules).bg || '#64748B',
                            programmeName: grp.name.replace('\n', ' '),
                            cohortName: row.label,
                            className: (entry.blk.groupName || row.label || 'Unassigned').trim(),
                            startTime: entry.startTime,
                            endTime: entry.endTime,
                            position: 'same row',
                          } as TutorConflictEntry,
                        } : null;
                      })
                      .filter((point): point is { y: number; entry: TutorConflictEntry } => Boolean(point));
                    if (points.length < 2) return;
                    const ys = points.map(point => point.y);
                    const entries = points.map(point => ({
                      ...point.entry,
                      position: point.y === Math.min(...ys) ? 'upper' : 'lower',
                    } as TutorConflictEntry));
                    connectors.push({
                      key: `${rowTargetKey}-tutor-conflict-${connectorKey}`,
                      x: getDateCenter(datePos),
                      top: Math.min(...ys),
                      bottom: Math.max(...ys),
                      labels: entries.map(entry => entry.moduleName),
                      date: a.date,
                      tutor: a.tutor,
                      color: tutorConflictColorMap.get(connectorKey) || tutorConflictColor(connectorKey),
                      points: points.map((point, pointIndex) => ({ ...point, entry: entries[pointIndex] })),
                      entries,
                    });
                  });

                  return connectors;
                })();

                const leftLabels = rowMetrics?.leftLabels || [];
                const cohortDropShadow = isCohortDragOver
                  ? dragOver.position === 'after'
                    ? `inset 0 -2px 0 ${rowColor}`
                    : `inset 0 2px 0 ${rowColor}`
                  : undefined;

                return (
                  <div
                    key={row.id}
                    data-row-target={rowTargetKey}
                    data-plan-source={row.planSource}
                    data-manual-match-id={row.mergeMatch?.method === 'manual' ? row.mergeMatch.id : undefined}
                    data-merge-match-id={row.mergeMatch?.id}
                    data-merge-match-method={row.mergeMatch?.method}
                    data-lms-cohort={referenceSource ? row.label : undefined}
                    data-lms-cohort-date={referenceSource ? row.dateLbl : undefined}
                    style={{
                      borderTop: `1px solid ${rowColor}${emphasizeCohortBounds ? '2A' : '14'}`,
                      ...(row.mergeMatch ? { outline: '1px solid #0F766E', outlineOffset: '-1px' } : {}),
                      ...(cohortDropShadow ? { boxShadow: cohortDropShadow } : {}),
                    }}
                    onDragOver={canManageCohorts ? (e) => handleDragOver(e, { type: 'cohort', groupIdx: gi, rowIdx: ri, position: getCohortDropPosition(e) }) : undefined}
                    onDragLeave={canManageCohorts ? handleDragLeave : undefined}
                    onDrop={canManageCohorts ? (e) => handleCohortDrop(e, gi, ri) : undefined}
                  >
                    {/* Cohort header strip */}
                    <div className="flex relative" style={{ height: COHORT_H, background: 'transparent' }}>
                      <div
                        className="shrink-0 flex items-center px-3 border-r bg-white relative"
                        style={{
                          width: leftW,
                          borderColor: isFocusedCohort ? '#DC2626' : '#E5E7EB',
                          position: 'sticky',
                          left: 0,
                          zIndex: 20,
                          boxShadow: isFocusedCohort ? 'inset 0 0 0 2px #DC2626, 0 0 0 2px rgba(220,38,38,0.10)' : undefined,
                        }}
                      >
                        {/* Coloured left accent */}
                        <div className="absolute left-0 top-0 bottom-0 w-1" style={{ background: rowColor }} />
                        <div className={`pl-2.5 flex min-w-0 flex-1 ${row.planSource ? 'flex-col items-start gap-0.5' : 'items-center gap-2'}`}
                          draggable={canManageCohorts}
                          onDragStart={canManageCohorts ? (e) => handleCohortDragStart(e, gi, ri) : undefined}
                          onDragEnd={handleDragEnd}
                          style={{ cursor: canManageCohorts ? 'grab' : undefined, ...(mergedSources ? { maxWidth: sourceLabelW - 24 } : {}) }}
                        >
                          {canManageCohorts && (
                            <span
                              className="w-5 h-5 flex items-center justify-center rounded text-gray-400 bg-gray-100 shrink-0 cursor-grab active:cursor-grabbing"
                              title="Drag cohort to reorder"
                              aria-hidden="true"
                            >
                              <i className="ri-draggable" style={{ fontSize: '12px' }} />
                            </span>
                          )}
                          {row.planSource && <span className="font-extrabold leading-none" style={{ color: rowColor, fontSize: '8px' }}>{row.planSource} Training Plan{row.mergeMatch && ` · ${row.mergeMatch.method === 'manual' ? 'Manual' : 'Automatic'} match`}</span>}
                          <div className="flex min-w-0 items-center gap-2">
                            {!referenceSource && !mergedSources && onViewCohortLearners ? (() => {
                              const summary = cohortLearners?.get(row.id);
                              const countText = summary?.total == null ? '' : ` - ${summary.total} learner${summary.total === 1 ? '' : 's'}`;
                              return (
                                <button
                                  type="button"
                                  draggable={false}
                                  onClick={event => {
                                    event.stopPropagation();
                                    onViewCohortLearners({
                                      programmeName: grp.name.replace('\n', ' '),
                                      cohorts: grp.rows.map(item => ({ id: item.id, label: item.label })),
                                      focusCohortId: row.id,
                                    });
                                  }}
                                  title={`${row.label}${countText}. Click to see the learners.`}
                                  data-testid="cohort-learners-button"
                                  className="min-w-0 truncate text-left font-extrabold leading-tight text-gray-800 underline-offset-2 hover:text-kbc-navy hover:underline"
                                  style={{ fontSize: '10px' }}
                                >
                                  {row.label}
                                </button>
                              );
                            })() : (
                              <p className="font-extrabold text-gray-800 truncate leading-tight" style={{ fontSize: '10px' }} title={row.label}>
                                {row.label}
                              </p>
                            )}
                            <span className="text-gray-400 whitespace-nowrap shrink-0" style={{ fontSize: '7.5px' }}>
                              {row.dateLbl}
                            </span>
                          </div>
                        </div>
                        {canManageAny && (
                          <div className="flex items-center gap-1 ml-1 shrink-0">
                            {canManageCohorts && <button onClick={() => onEditRow(gi, ri)} title="Edit cohort"
                              className="w-5 h-5 flex items-center justify-center rounded cursor-pointer transition-all hover:scale-110"
                              style={{ background: rowColor, color: '#fff' }}>
                              <i className="ri-edit-line" style={{ fontSize: '8px' }} />
                            </button>}
                            {canAddCohorts && onCloneRow && (
                              <button onClick={() => onCloneRow(gi, ri)} title="Clone cohort"
                                className="w-5 h-5 flex items-center justify-center rounded cursor-pointer transition-all hover:scale-110"
                                style={{ background: rowColor, color: '#fff' }}>
                                <i className="ri-file-copy-line" style={{ fontSize: '8px' }} />
                              </button>
                            )}
                            {canDeleteCohorts && <button onClick={() => { void handleDeleteRequest(gi, ri, row.label); }} title="Delete cohort"
                              className="w-5 h-5 flex items-center justify-center rounded cursor-pointer transition-all hover:scale-110 bg-gray-100 text-gray-400 hover:bg-red-50 hover:text-red-600"
                              >
                              <i className="ri-delete-bin-line" style={{ fontSize: '8px' }} />
                            </button>}
                          </div>
                        )}
                      </div>
                      {/* Timeline: cohort span indicator */}
                      <div className="flex-1 relative overflow-hidden" style={{ background: tunnelBg }}>
                        {row.mergeMatch && <p className="truncate px-3 py-2 text-xs font-bold text-teal-900" title={row.mergeMatch.label}>
                          {row.mergeMatch.label}
                        </p>}
                        {/* Now line */}
                        {nowPos && (
                          <div className="absolute inset-y-0 pointer-events-none"
                            style={{ left: nowPos.left, zIndex: NOW_LINE_Z_INDEX, ...NOW_LINE_STYLE }} />
                        )}
                      </div>
                    </div>

                    {/* Module rows */}
                    <div className="flex relative" style={{ height: totalModuleH || MODULE_H, borderBottom: `1px solid ${rowColor}${emphasizeCohortBounds ? '2A' : '14'}` }}>
                      {/* Left panel: stacked module entries */}
                      <div className="shrink-0 border-r bg-white relative" style={{ width: leftW, borderColor: '#E5E7EB', position: 'sticky', left: 0, zIndex: 20 }}>
                        <div className="absolute left-0 top-0 bottom-0 w-1" style={{ background: rowColor }} />
                        {ganttRows.length === 0 ? (
                          <div className="pl-6 flex items-center h-full">
                            <span className="text-xs text-gray-300 italic">No modules</span>
                          </div>
                        ) : leftLabels.map(entry => (
                          <div key={entry.key} className="absolute inset-x-0 px-2" style={{ top: entry.top, height: entry.height }}>
                            <div
                              className={`h-full rounded-lg border bg-white/96 shadow-[0_1px_2px_rgba(15,23,42,0.05)] flex gap-1.5 pl-4 pr-2 ${referenceSource ? 'items-start py-3' : 'items-center'}`}
                              style={{ borderColor: `${entry.color}24` }}
                            >
                              <span className="shrink-0 rounded-sm" style={{ width: 8, height: 8, background: entry.color }} />
                              <div className="min-w-0 flex-1">
                                <p className={`font-bold text-gray-800 leading-tight ${referenceSource ? 'whitespace-normal break-words' : 'truncate'}`} style={{ fontSize: referenceSource ? '11px' : '9px' }} title={entry.label}>
                                  {entry.label}
                                </p>
                                {entry.meta && (
                                  <p className="mt-1 text-gray-400 leading-tight" style={{ fontSize: referenceSource ? '9px' : '7.5px' }}>{entry.meta}</p>
                                )}
                              </div>
                              {canAddCohorts && onCloneGroup && entry.label && (
                                <button
                                  type="button"
                                  onClick={() => onCloneGroup(gi, ri, entry.label)}
                                  title={`Clone group ${entry.label}`}
                                  className="flex h-5 w-5 shrink-0 items-center justify-center rounded text-gray-400 transition-all hover:scale-110 hover:bg-gray-100 hover:text-kbc-navy"
                                >
                                  <i className="ri-file-copy-line" style={{ fontSize: '9px' }} />
                                </button>
                              )}
                            </div>
                          </div>
                        ))}
                      </div>

                      {/* Timeline area */}
                      <div className="flex-1 relative overflow-hidden" style={{ background: tunnelBg }}>
                        {row.mergeMatch?.dateWarning && <p className="relative z-10 px-3 py-4 text-xs font-semibold text-amber-900">
                          {row.mergeMatch.moduleName} · {row.mergeMatch.dateWarning}
                        </p>}

                        {/* Column gridlines */}
                        {zoom !== 'day' && (
                          <div className="absolute inset-0 flex pointer-events-none">
                            {cols.map((c, ci) => (
                              <div key={c.key} className="shrink-0 border-r"
                                style={{
                                  width: c.widthPx,
                                  borderColor: getGridColumnStyle(c, ci).borderColor,
                                  background: getGridColumnStyle(c, ci).background,
                                  boxShadow: isZoomedGrid && isCurrentColumn(c.startDate, c.endDate)
                                    ? 'inset 0 0 0 1px rgba(247,168,0,0.22)'
                                    : undefined,
                                }} />
                            ))}
                          </div>
                        )}

                        {/* Continue each group boundary across its module bars. */}
                        <div className="absolute inset-0 pointer-events-none" aria-hidden="true">
                          {leftLabels.slice(1).map(entry => (
                            <div key={entry.key} className="absolute left-0 right-0 border-t border-slate-200/70" style={{ top: entry.top }} />
                          ))}
                        </div>

                        {/* Module bars */}
                        {moduleLayouts.map(layout => renderBar(
                          layout.blk,
                          row.label,
                          rowColor,
                          grp,
                          gi,
                          ri,
                          rowHolidays,
                          layout.top,
                          layout.height,
                        ))}

                        {/* Tutor conflict connectors */}
                        {tutorConflictConnectors.map(connector => (
                          <div
                            key={connector.key}
                            className="absolute pointer-events-none"
                            style={{
                              left: connector.x,
                              top: connector.top,
                              height: Math.max(1, connector.bottom - connector.top),
                              transform: 'translateX(-50%)',
                              zIndex: 18,
                            }}
                          >
                            <div
                              className="h-full"
                              style={{
                                borderLeft: `1.5px dashed ${connector.color}`,
                                opacity: 0.5,
                                mixBlendMode: 'multiply',
                              }}
                            />
                            {connector.points.map((point, pointIndex) => (
                              <span
                                key={`${connector.key}-${point.entry.moduleName}-${pointIndex}`}
                                className="pointer-events-auto absolute left-1/2 flex h-4 w-4 cursor-pointer items-center justify-center rounded-full border-[3px] border-white shadow"
                                style={{
                                  top: point.y - connector.top,
                                  transform: 'translate(-50%, -50%)',
                                  background: connector.color,
                                  boxShadow: `0 0 0 1px rgba(15,23,42,0.45), 0 0 0 4px ${connector.color}33`,
                                }}
                                onMouseEnter={event => {
                                  event.stopPropagation();
                                  setTooltip(null);
                                  setClashTip(null);
                                  setBadgeTip(null);
                                  setExtensionTip(null);
                                  setTutorConflictTip({
                                    labels: connector.labels,
                                    entries: connector.entries,
                                    activeIndex: pointIndex,
                                    tutor: connector.tutor,
                                    date: connector.date,
                                    color: connector.color,
                                    x: event.clientX,
                                    y: event.clientY,
                                  });
                                }}
                                onMouseMove={event => {
                                  event.stopPropagation();
                                  scheduleFloatingTipMove('tutorConflict', event.clientX, event.clientY);
                                }}
                                onMouseLeave={event => {
                                  event.stopPropagation();
                                  setTutorConflictTip(null);
                                }}
                              />
                            ))}
                          </div>
                        ))}

                        {/* Now line — rendered last so it appears above module bars */}
                        {nowPos && (
                          <div className="absolute top-0 bottom-0 pointer-events-none"
                            style={{ left: nowPos.left, zIndex: NOW_LINE_Z_INDEX, ...NOW_LINE_STYLE }}>
                            {gi === 0 && ri === 0 && (
                              <div className="absolute -top-px left-0" style={{ transform: 'translateX(-50%)' }}>
                                <span className="font-extrabold px-2 py-0.5 rounded-full whitespace-nowrap shadow-sm ring-2 ring-white"
                                  style={{ fontSize: '8px', background: '#F7A800', color: '#1B2A4A', display: 'block' }}>NOW</span>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}

              {grp.rows.length === 0 && (
                <div className="flex items-center" style={{ height: MODULE_H, background: 'transparent' }}>
                  <div className="shrink-0 flex items-center justify-center border-r border-gray-200 bg-white" style={{ width: leftW, height: MODULE_H, position: 'sticky', left: 0, zIndex: 20 }}>
                    <span className="text-xs text-gray-300 italic pl-4">No cohorts yet</span>
                  </div>
                  <div className="flex-1 flex items-center justify-center">
                    {canAddCohorts ? (
                      <button onClick={() => onAddRow(gi)}
                        className="flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-lg cursor-pointer transition-all border-2 border-dashed"
                        style={{ color: grp.color, borderColor: `${grp.color}50` }}>
                        <i className="ri-add-line" />
                        Add first cohort
                      </button>
                    ) : (
                      <span className="text-xs text-gray-400">Read-only access</span>
                    )}
                  </div>
                </div>
              )}
            </div>
          );
          })}

        </div>
        </div>
      </div>

      <div className="pointer-events-none absolute inset-0 z-30 p-4 pb-7">
        <div className="sticky ml-auto w-fit" style={{ top: 'calc(100dvh - 88px - env(safe-area-inset-bottom, 0px))' }}>
          <button
            type="button"
            onClick={navigateToNow}
            aria-label="Go to today's line"
            title={`Go to today: ${formatDate(todayKey)}`}
            className="pointer-events-auto flex h-12 w-12 cursor-pointer items-center justify-center rounded-full border-2 border-white bg-kbc-navy text-white shadow-lg transition-colors hover:bg-kbc-navy-light focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-kbc-amber"
          >
            <LocateFixed size={22} aria-hidden="true" />
          </button>
        </div>
      </div>

      {fixedScrollbarBounds.visible && (
        <div
          className="training-plan-gantt-fixed-scrollbar"
          style={{ left: fixedScrollbarBounds.left, width: fixedScrollbarBounds.width }}
        >
          <div
            ref={fixedScrollbarRef}
            className="training-plan-gantt-fixed-scrollbar-track"
            onScroll={handleFixedScrollbarScroll}
          >
            <div style={{ width: totalWidth + leftW, height: 1 }} />
          </div>
        </div>
      )}

      {tooltip && <ModuleTooltip data={tooltip} currentDate={currentDate} onClose={() => setTooltip(null)} />}
      {clashTip && <ClashTooltip marker={clashTip.marker} x={clashTip.x} y={clashTip.y} />}
      {badgeTip && <BadgeTooltip data={badgeTip} />}
      {extensionTip && <ExtensionTooltip data={extensionTip} />}
      {tutorConflictTip && <TutorConflictTooltip data={tutorConflictTip} />}

      {editChoice && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div className="absolute inset-0 bg-slate-950/35 backdrop-blur-[5px]" onClick={() => setEditChoice(null)} />
          <div className="relative w-full max-w-2xl overflow-hidden rounded-xl bg-white shadow-2xl">
            <div className="flex items-start justify-between gap-4 px-5 py-4" style={{ background: '#1B2A4A' }}>
              <div className="min-w-0">
                <p className="text-xs font-semibold text-white/60">{editChoice.programmeName} - {editChoice.cohortLabel}</p>
                <h3 className="mt-1 text-base font-extrabold text-white">Choose What To Edit</h3>
                <p className="mt-1 text-xs text-white/70">{editChoice.moduleLabel}</p>
              </div>
              <button onClick={() => setEditChoice(null)} className="flex h-8 w-8 items-center justify-center rounded-full text-white/60 transition-colors hover:bg-white/15 hover:text-white">
                <i className="ri-close-line text-lg" />
              </button>
            </div>
            <div className="grid gap-3 bg-gray-50 p-4 md:grid-cols-3">
              <button
                type="button"
                onClick={() => {
                  const target = editChoice;
                  setEditChoice(null);
                  onEditRow(target.groupIdx, target.rowIdx, target.blk.id, true);
                }}
                className="rounded-xl border border-gray-200 bg-white p-4 text-left transition-all hover:border-kbc-navy hover:shadow-md"
              >
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-kbc-navy text-white">
                  <i className="ri-calendar-schedule-line" />
                </span>
                <span className="mt-3 block text-sm font-extrabold text-kbc-navy">Edit schedule assignment</span>
                <span className="mt-1 block text-xs leading-5 text-gray-500">
                  Change this specific cohort module: dates, tutor, coach, time, notes, and placement.
                </span>
                <span className="mt-3 block text-xs font-semibold text-gray-400">
                  {editChoice.blk.groupName || 'Selected group'} - {formatDateShort(editChoice.blk.startDate)} to {formatDateShort(editChoice.blk.endDate)}
                </span>
              </button>

              <button
                type="button"
                onClick={() => {
                  const target = editChoice.catalogModule;
                  if (!target || !onEditCatalogModule) return;
                  onEditCatalogModule(target.id);
                }}
                disabled={!editChoice.catalogModule || !onEditCatalogModule}
                className="rounded-xl border border-gray-200 bg-white p-4 text-left transition-all hover:border-kbc-navy hover:shadow-md disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:border-gray-200 disabled:hover:shadow-none"
              >
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white">
                  <i className="ri-puzzle-line" />
                </span>
                <span className="mt-3 block text-sm font-extrabold text-kbc-navy">Edit module catalogue</span>
                <span className="mt-1 block text-xs leading-5 text-gray-500">
                  Change the shared module definition: session count, colour, notes, and session names.
                </span>
                <span className="mt-3 block text-xs font-semibold text-gray-400">
                  {editChoice.catalogModule ? `${editChoice.catalogModule.name} - ${editChoice.catalogModule.sessions || 0} sessions` : 'No matching catalogue module found'}
                </span>
              </button>

              <button
                type="button"
                onClick={() => {
                  const target = editChoice;
                  if (!onViewMonthlyBreakdown) return;
                  setEditChoice(null);
                  onViewMonthlyBreakdown(target.groupIdx, target.rowIdx, target.blk.id);
                }}
                disabled={!onViewMonthlyBreakdown}
                className="rounded-xl border border-gray-200 bg-white p-4 text-left transition-all hover:border-kbc-navy hover:shadow-md disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:border-gray-200 disabled:hover:shadow-none"
              >
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-600 text-white">
                  <i className="ri-calendar-check-line" />
                </span>
                <span className="mt-3 block text-sm font-extrabold text-kbc-navy">Module Overview</span>
                <span className="mt-1 block text-xs leading-5 text-gray-500">
                  View monthly breakdown, mapped subprogramme students, sessions, holidays, and delivery details.
                </span>
                <span className="mt-3 block text-xs font-semibold text-gray-400">
                  {formatDateShort(editChoice.blk.startDate)} to {formatDateShort(editChoice.blk.endDate)}
                </span>
              </button>
            </div>
          </div>
        </div>
      )}

      {holidayTip && (
        <div
          role="tooltip"
          className="fixed pointer-events-none z-50"
          style={{ left: Math.max(8, Math.min(holidayTip.x + 14, window.innerWidth - 320)), top: Math.max(8, Math.min(holidayTip.y - 8, window.innerHeight - 260)), maxWidth: 'calc(100vw - 16px)' }}
        >
          <div className="bg-white rounded-xl border border-gray-200 shadow-lg overflow-hidden" style={{ width: 304, maxWidth: 'calc(100vw - 16px)' }}>
            <div className="px-3 py-2 flex items-center gap-2" style={{ background: holidayTip.h.color }}>
              <i className="ri-calendar-close-line text-sm" style={{ color: '#334155' }} />
              <span className="font-extrabold text-sm" style={{ color: '#334155' }}>{holidayTip.h.label}</span>
            </div>
            <div className="px-3 py-2 flex flex-col gap-1">
              <div className="flex items-center gap-1.5">
                <span className="inline-block w-2 h-2 rounded-full shrink-0" style={{ background: holidayTip.h.color }} />
                <span className="text-xs" style={{ color: '#334155' }}>{holidayTip.h.type}</span>
              </div>
              {holidayTip.h.sourceHolidays?.length ? <>
                <p className="mt-1 text-[10px] font-bold uppercase tracking-wide text-violet-700">Actual holiday{holidayTip.h.sourceHolidays.length > 1 ? 's' : ''}</p>
                {holidayTip.h.sourceHolidays.map(day => <div key={day.id} className="text-xs text-gray-900">
                  <p className="font-semibold">{day.label}</p>
                  <p>{holidayDateLabel(day.startDate)}{day.endDate !== day.startDate && <> → {holidayDateLabel(day.endDate)}</>}</p>
                </div>)}
                <div className="mt-1 border-t border-violet-100 pt-2 text-xs text-violet-900">
                  <p className="font-bold">Week off (Monday–Friday)</p>
                  <p>{holidayDateLabel(holidayTip.h.startDate)} → {holidayDateLabel(holidayTip.h.endDate)}</p>
                </div>
              </> : <p className="text-xs font-semibold" style={{ color: '#334155' }}>
                {new Date(holidayTip.h.startDate).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}
                {' → '}
                {new Date(holidayTip.h.endDate).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })}
              </p>}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
