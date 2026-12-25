<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from "vue";
import AppIcon from "./ui/AppIcon.vue";
import CareerGantt from "./charts/CareerGantt.vue";
import IdentityBands from "./IdentityBands.vue";
import TrajectoryStrip from "./TrajectoryStrip.vue";
import CentralCommitteeBadge from "./central/CentralCommitteeBadge.vue";
import PartyRoleBadge from "./central/PartyRoleBadge.vue";
import { showCentralCommittee, visiblePartyRoles } from "@/utils/partyRoles";
import { useAppStore, useOfficerStore } from "@/stores/app";
import { useCentralStore } from "@/stores/central";
import { getOfficer, getCareer } from "@/api/client";
import { useDetailRecord } from "@/composables/useDetailRecord";
import { ageOf, categoryColor, formatDate, formatMonth, initials } from "@/utils/format";
import type { Member } from "@/types";

const officer = useOfficerStore();
const central = useCentralStore();
const props = defineProps<{id:number; date:string}>();
const { data:profile,loading:loadingProfile,error,load:reload }=useDetailRecord(signal=>getOfficer(props.id, props.date, signal));
const { data:career,loading:loadingCareer,error:careerError,load:reloadCareer }=useDetailRecord(signal=>getCareer(props.id,{},signal));
const app = useAppStore();
const TermDossier = defineAsyncComponent(() => import("./TermDossier.vue"));
const postsOnly = ref(false);
const hasResume = ref<boolean>();
const linked = ref(false);
const day = computed(() => profile.value?.as_of ?? props.date);
const scope = computed(() => app.vocabulary?.temporal_scope);
const inScope = computed(() => scope.value && day.value >= scope.value.coverage_start &&
  day.value <= scope.value.coverage_end);
const showDossier = computed(() => scope.value && !postsOnly.value && (inScope.value || hasResume.value !== false));
const person = computed(() => profile.value?.officer ?? null);


const committee = computed(() => {
  const badge = person.value ? central.committeeFor(person.value.id, day.value) : null;
  if (inScope.value && badge?.term === scope.value?.ordinal && !linked.value) return null;
  return badge;
});
const partyRoles = computed(() =>
  person.value ? central.partyRolesFor(person.value.id, day.value) : [],
);
watch(
  [() => person.value?.id, day],
  ([id, date]) => {
    linked.value = false;
    hasResume.value = undefined;
    postsOnly.value = false;
    if (id) void central.loadCommittee(id, date);
  },
  { immediate: true },
);

const age = computed(() =>
  person.value ? ageOf(person.value.birth_year, day.value) : null,
);

const currentPositions = computed<Member[]>(() => profile.value?.current ?? []);

const fieldNames: Record<string, string> = {
  gender: "性别", birth_year: "出生年", birth_month: "出生月", native_place: "籍贯",
  ethnicity: "民族", party_join_date: "入党", work_start_date: "参加工作",
  education: "学历", degree: "学位", school: "院校", bio: "简历摘记",
};
const facts = computed(() => {
  if (!person.value) return [];
  const { birth_year: year, birth_month: month } = person.value;
  const items = [
    ["出生", year ? `${year} 年${month ? ` ${month} 月` : ""}` : (person.value.birth_year_verified === false ? "待核验" : "待补充")],
    ["性别", person.value.gender === "F" ? "女" : person.value.gender === "M" ? "男" : "待补充"],
    ["籍贯", person.value.native_place ?? "待补充"],
    ["民族", person.value.ethnicity ?? "待补充"],
    ["入党", person.value.party_join_date ? formatMonth(person.value.party_join_date) : "待补充"],
    ["参加工作", person.value.work_start_date ? formatMonth(person.value.work_start_date) : "待补充"],
    ["学历", [person.value.education, person.value.degree].filter(Boolean).join(" / ") || "待补充"],
    ...(person.value.school ? [["院校", person.value.school]] : []),
  ];
  return items;
});

const legend = [
  { key: "party", label: "党委" },
  { key: "congress", label: "人大" },
  { key: "government", label: "政府" },
  { key: "cppcc", label: "政协" },
];

const events = computed(() => profile.value?.events ?? []);
const previousPosition = computed(() => profile.value?.previous ?? null);
const nextPosition = computed(() => profile.value?.next ?? null);

function statusClass(status: string | undefined): string {
  switch (status) {
    case "active":
      return "border-jade/35 bg-jade/10 text-jade";
    case "under_investigation":
      return "border-gold/40 bg-gold/10 text-gold";
    case "expelled":
      return "border-vermilion/40 bg-vermilion/10 text-vermilion-bright";
    case "retired":
      return "border-white/15 bg-white/[0.04] text-paper-dim";
    case "deceased":
      return "border-white/10 bg-white/[0.03] text-paper-faint";
    default:
      return "border-white/10 bg-white/[0.02] text-paper-faint";
  }
}

function contextPeriod(member: Member | null): string {
  if (!member) return "";
  const start = member.start_precision === "snapshot"
    ? "起始待考"
    : formatDate(member.start_date, "YYYY.MM");
  return `${start} — ${member.end_date ? formatDate(member.end_date, "YYYY.MM") : "至今"}`;
}

function openSeat(member: Member): void {
  if (!member.region_code || !member.region_name) return;
  void officer.openSeat(
    {
      regionCode: member.region_code,
      regionName: member.region_name,
      seatKey: member.seat_key,
      title: member.title,
      category: member.category,
    },
    day.value,
  );
}
</script>

<template>
  <div class="min-h-0 flex-1 overflow-y-auto overscroll-contain">
    <!-- loading -->
    <div v-if="!person && loadingProfile" class="px-6 py-8 sm:px-8">
      <div class="flex gap-5">
        <div class="skeleton h-16 w-16 rounded-lg" />
        <div class="flex-1 space-y-3">
          <div class="skeleton h-8 w-40 rounded" />
          <div class="skeleton h-3 w-64 rounded" />
        </div>
      </div>
      <div class="mt-8 space-y-2">
        <div class="skeleton h-3 w-full rounded" />
        <div class="skeleton h-3 w-5/6 rounded" />
        <div class="skeleton h-3 w-2/3 rounded" />
      </div>
      <div class="mt-10 h-40 rounded-lg border border-white/[0.06] bg-white/[0.02]" />
    </div>

    <!-- error -->
    <div v-else-if="error && !person" class="flex flex-col items-center justify-center px-8 py-24 text-center">
      <AppIcon name="info" :size="24" class="text-vermilion-bright" />
      <p class="mt-3 text-sm text-paper">档案加载失败</p>
      <p class="mt-1 text-[11px] text-paper-faint">{{ error }}</p>
      <button class="btn-ghost mt-4" @click="reload()">
        重试
      </button>
    </div>

    <template v-else-if="person">
      <!-- identity -->
      <div class="relative overflow-hidden px-6 pb-6 pt-6 sm:px-8">
        <div class="pointer-events-none absolute -right-20 -top-24 h-64 w-64 rounded-full bg-[radial-gradient(circle,rgba(200,73,47,.13),transparent_65%)]" />
        <div class="relative flex items-start gap-4 sm:gap-5">
          <div
            class="flex h-16 w-16 shrink-0 items-center justify-center rounded-lg border border-vermilion/30 bg-vermilion/[0.08] font-display text-2xl text-vermilion-bright"
          >
            {{ initials(person.name) }}
          </div>
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <h2 class="font-display text-[34px] leading-none tracking-wide text-paper">
                {{ person.name }}
              </h2>
              <span v-if="age" class="text-[11px] text-paper-faint">{{ age }} 岁</span>
              <PartyRoleBadge :roles="visiblePartyRoles(partyRoles)" />
              <CentralCommitteeBadge
                v-if="showCentralCommittee(partyRoles) || !partyRoles.length"
                :committee="committee"
              />
              <span v-if="committee?.status_note" class="text-[9px] leading-snug text-paper-faint">
                {{ committee.status_note }}
              </span>
              <span v-if="person.gender" class="text-[11px] text-paper-faint">
                {{ person.gender === "F" ? "女" : "男" }}
              </span>
              <span
                v-if="profile"
                class="rounded-full border px-2 py-0.5 text-[9px]"
                :class="statusClass(profile.status)"
              >
                {{ profile.status_label }}
              </span>
            </div>
            <div class="mt-2.5 flex flex-wrap items-center gap-1.5">
              <span
                v-for="member in currentPositions.slice(0, 4)"
                :key="`${member.tenure_id}`"
                class="inline-flex items-center gap-1 rounded-full border border-white/10 bg-white/[0.04] px-2 py-0.5 text-[10px] text-paper-dim"
              >
                <span class="h-1 w-1 rounded-full" :style="{ backgroundColor: categoryColor(member.category) }" />
                {{ member.region_short_name ? `${member.region_short_name} · ` : "" }}{{ member.title }}
              </span>
              <span v-if="!currentPositions.length" class="chip">当前无在任记录</span>
            </div>
          </div>
        </div>

        <p v-if="person.bio" class="relative mt-5 max-w-[640px] text-[12px] leading-7 text-paper-dim">
          <span class="block text-[10px] text-paper-faint">简历摘记（不随观察日变化）</span>
          {{ person.bio }}
        </p>

        <div class="relative mt-5 grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-3">
          <div v-for="item in facts" :key="item[0]" class="flex items-baseline gap-2 border-b border-white/[0.05] pb-1.5">
            <span class="w-14 shrink-0 text-[9px] tracking-wider text-paper-faint">{{ item[0] }}</span>
            <span class="min-w-0 text-[11px] text-paper-dim">{{ item[1] }}</span>
          </div>
        </div>

        <details v-if="person.profile_evidence?.length" class="source-note relative mt-3">
          <summary><span class="source-note-mark">注</span> 资料出处 · {{ person.profile_evidence.length }} 条</summary>
          <div class="source-note-body">
            <p class="source-note-meta">未标注依据的字段待核对；任职以选定时点为准。</p>
            <div v-for="ref in person.profile_evidence" :key="ref.source_id + ref.locator" class="source-note-row">
              <a :href="ref.source.url" target="_blank" rel="noopener noreferrer" class="source-note-link">
                {{ ref.source.title }} ↗
              </a>
              <p class="source-note-meta">
                {{ ref.source.publisher }} · {{ ref.locator }}<span v-if="ref.source.published_at"> · {{ ref.source.published_at }}</span>
              </p>
              <p class="source-note-meta">{{ ref.fields.map(key => fieldNames[key] ?? key).join("、") }}</p>
            </div>
          </div>
        </details>
        <div v-if="inScope || hasResume" class="relative mt-5 flex flex-wrap gap-1 text-xs">
          <button class="history-tab" :aria-pressed="!postsOnly" title="查看完整履历时间轴" @click="postsOnly = false">个人履历</button>
          <button class="history-tab" :aria-pressed="postsOnly" title="按岗位查看十八大以来任职" @click="postsOnly = true">十八大以来任职</button>
        </div>
        <div v-if="career && !showDossier" class="relative mt-5 grid grid-cols-4 divide-x divide-white/[0.07] rounded-lg border border-white/[0.07] bg-white/[0.02]">
          <div class="px-3 py-2.5">
            <div class="label-eyebrow">任职段</div>
            <div class="mt-1 font-display text-lg leading-none text-paper tabular-nums">{{ career.summary.span_count }}</div>
          </div>
          <div class="px-3 py-2.5">
            <div class="label-eyebrow">跨省</div>
            <div class="mt-1 font-display text-lg leading-none text-paper tabular-nums">{{ career.summary.province_count }}</div>
          </div>
          <div class="px-3 py-2.5">
            <div class="label-eyebrow">代理</div>
            <div class="mt-1 font-display text-lg leading-none text-paper tabular-nums">{{ career.summary.acting_count }}</div>
          </div>
          <div class="px-3 py-2.5">
            <div class="label-eyebrow">观察区间</div>
            <div class="mt-1 text-[10px] tabular-nums text-paper-dim">
              {{ formatDate(career.range.from, "YYYY") }}—{{ formatDate(career.range.to, "YYYY") }}
            </div>
          </div>
        </div>

        <div v-if="!showDossier" class="relative mt-4 grid gap-2 sm:grid-cols-2">
          <div class="rounded-lg border border-white/[0.07] bg-white/[0.02] p-3">
            <div class="label-eyebrow">任职前</div>
            <template v-if="previousPosition">
              <div class="mt-1.5 truncate text-[12px] text-paper">{{ previousPosition.title }}</div>
              <div class="mt-1 text-[9px] text-paper-faint">
                {{ previousPosition.region_name ?? "中央机构" }} · {{ previousPosition.rank_label }}
                <span class="mx-1 text-white/15">|</span>{{ contextPeriod(previousPosition) }}
              </div>
            </template>
            <p v-else class="mt-1.5 text-[10px] text-paper-faint/70">暂无更早的公开任职记录</p>
          </div>
          <div class="rounded-lg border border-white/[0.07] bg-white/[0.02] p-3">
            <div class="label-eyebrow">离任后</div>
            <template v-if="nextPosition">
              <div class="mt-1.5 truncate text-[12px] text-paper">{{ nextPosition.title }}</div>
              <div class="mt-1 text-[9px] text-paper-faint">
                {{ nextPosition.region_name ?? "中央机构" }} · {{ nextPosition.rank_label }}
                <span class="mx-1 text-white/15">|</span>{{ contextPeriod(nextPosition) }}
              </div>
            </template>
            <p v-else class="mt-1.5 text-[10px]" :class="profile?.status === 'active' ? 'text-jade' : 'text-paper-faint'">
              {{ profile?.status === "active" ? "现任，暂无后续任职" : (profile?.status_label ?? "待补充") }}
            </p>
          </div>
        </div>

        <div v-if="events.length && !showDossier" class="relative mt-3 rounded-lg border border-white/[0.07] bg-white/[0.015] p-3">
          <div class="label-eyebrow">状态与去向</div>
          <div class="mt-2 space-y-2">
            <div v-for="event in events" :key="event.id" class="flex gap-3 border-l border-white/10 pl-3">
              <div class="w-14 shrink-0 text-[9px] tabular-nums text-paper-faint">
                {{ formatDate(event.event_date, "YYYY.MM") }}
              </div>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-2">
                  <span class="text-[11px] text-paper">{{ event.title }}</span>
                  <span v-if="event.verified" class="rounded border border-jade/30 px-1 text-[8px] text-jade">已核</span>
                </div>
                <p v-if="event.description" class="mt-0.5 text-[9px] leading-relaxed text-paper-faint">
                  {{ event.description }}
                </p>
                <details v-if="event.source_url || event.source_title" class="source-note">
                  <summary><span class="source-note-mark">注</span> 事件来源</summary>
                  <div class="source-note-body">
                    <a v-if="event.source_url" :href="event.source_url" target="_blank" rel="noopener noreferrer"
                      class="source-note-link">{{ event.source_title ?? "公开报道" }} ↗</a>
                    <span v-else>{{ event.source_title }}</span>
                  </div>
                </details>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- career -->
      <section class="border-t border-white/[0.07] px-4 pb-8 pt-5 sm:px-6">
        <TermDossier v-if="scope" v-show="showDossier" :key="person.id + ':' + day" :officer-id="person.id"
          :day="day" :scope="scope" @linked="linked = $event" @available="hasResume = $event" />
        <div v-if="!showDossier" class="flex flex-wrap items-end justify-between gap-2 px-2">
          <div>
            <div class="label-eyebrow">任职时间轴</div>
            <h3 class="mt-1 font-display text-[17px] tracking-wide text-paper">十八大以来岗位任职</h3>
          </div>
          <div class="flex flex-wrap items-center gap-2.5">
            <span v-for="item in legend" :key="item.key" class="chart-hint flex items-center gap-1">
              <span class="h-1.5 w-1.5 rounded-sm" :style="{ backgroundColor: categoryColor(item.key) }" />
              {{ item.label }}
            </span>
            <span class="chart-hint flex items-center gap-1">
              <span class="h-1.5 w-1.5 rounded-sm border border-dashed border-white/50" />
              代理（斜纹）
            </span>
            <span class="chart-hint">兼任（点线）</span>
          </div>
        </div>

        <div v-if="!showDossier" class="mt-3">
          <div v-if="loadingCareer" class="h-48 animate-pulse rounded-lg border border-white/[0.06] bg-white/[0.02]" />
          <p v-else-if="careerError" role="alert">{{ careerError }} <button class="text-jade" @click="reloadCareer()">重试</button></p>
          <template v-else-if="career">
            <CareerGantt :career="career" />
            <IdentityBands v-if="career.identity_bands?.length" class="mt-4 px-1" :bands="career.identity_bands"
              :range="{ coverage_start: career.range.from, coverage_end: career.range.to }"
              :as-of="day" compact />
            <TrajectoryStrip class="mt-4" :career="career" />
          </template>
          <p v-else class="rounded-lg border border-dashed border-white/10 px-4 py-10 text-center text-[11px] text-paper-faint">
            暂无 2012 年 11 月以来的岗位任职记录
          </p>
        </div>

        <div v-if="currentPositions.length" class="mt-6 px-2">
          <div class="label-eyebrow">当前职务 / 省级职务可查看席位沿革</div>
          <div class="mt-2 flex flex-wrap gap-1.5">
            <template v-for="member in currentPositions" :key="member.tenure_id">
              <button
                v-if="member.region_code"
                :data-seat="member.seat_key"
                class="inline-flex items-center gap-1.5 rounded-md border border-white/10 bg-white/[0.03] px-2 py-1 text-[10px] text-paper-dim transition hover:border-vermilion/35 hover:text-paper"
                @click="openSeat(member)"
              >
                <span class="h-1.5 w-1.5 rounded-full" :style="{ backgroundColor: categoryColor(member.category) }" />
                {{ member.title }}
                <span v-if="member.is_acting" class="text-vermilion-bright">代</span>
                <AppIcon name="chevron-right" :size="9" class="text-paper-faint" />
              </button>
              <span
                v-else
                class="inline-flex cursor-default items-center gap-1.5 rounded-md border border-white/[0.07] bg-white/[0.02] px-2 py-1 text-[10px] text-paper-dim"
                title="中央机构职务暂无地方席位沿革"
              >
                <span class="h-1.5 w-1.5 rounded-full" :style="{ backgroundColor: categoryColor(member.category) }" />
                {{ member.title }}
                <span class="text-[8px] text-paper-faint">中央</span>
              </span>
            </template>
          </div>
        </div>

        <p v-if="!showDossier" class="mt-6 px-2 text-[9px] leading-relaxed text-paper-faint/70">
          点击色条查看任职依据；代理为斜纹、兼任为点线。
        </p>
      </section>
    </template>
  </div>
</template>

<style scoped>
.history-tab { @apply rounded-md border border-transparent px-3 py-2 text-paper-dim; }
.history-tab:hover,.history-tab[aria-pressed=true] { @apply border-jade/30 bg-jade/10 text-jade; }
</style>
