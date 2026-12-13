// Global: window.TripWeaver (needs React 18 and ReactDOM 18)
export type IconName = 'check'|'plus'|'minus'|'close'|'lock'|'unlock'|'verified'|'info'|'alert'|'mountain'|'wave'|'food'|'heritage'|'leaf'|'user'|'pin';
export declare function formatINR(n: number): string;
export declare function budgetState(spent: number, budget: number): { key: 'ok'|'near'|'over'; icon: IconName; ratio: number; text: string };
export interface IconProps { name: IconName; size?: number; label?: string; }
export interface ButtonProps { variant?: 'primary'|'secondary'|'tertiary'|'delight'; size?: 'md'|'sm'; loading?: boolean; disabled?: boolean; icon?: IconName; onClick?: (e: any) => void; children: any; }
export interface ChoiceOption { value: string; label: string; description?: string; icon?: IconName; }
export interface ChoiceGroupProps { legend: string; hint?: string; options: ChoiceOption[]; multiple?: boolean; value?: string|string[]; defaultValue?: string|string[]; onChange?: (value: any) => void; }
export interface CounterProps { label: string; itemName?: string; hint?: string; min?: number; max?: number; value?: number; defaultValue?: number; onChange?: (n: number) => void; }
export interface SliderProps { label: string; min?: number; max?: number; step?: number; value?: number; defaultValue?: number; format?: (n: number) => string; onChange?: (n: number) => void; }
export interface ChipProps { tone?: 'neutral'|'brand'|'accent'; icon?: IconName; selected?: boolean; onToggle?: (next: boolean) => void; onRemove?: () => void; removeLabel?: string; children: any; }
export interface ProgressBarProps { label: string; value: number; max?: number; valueText?: string; }
export interface TabItem { id: string; label: string; day?: 1|2|3|4|5|6|7; content: any; }
export interface TabsProps { label: string; items: TabItem[]; value?: string; defaultValue?: string; onChange?: (id: string) => void; }
export interface TimelineBlockProps { day?: 1|2|3|4|5|6|7; time: string; title: string; costMin: number; costMax: number; costNote?: string; verified?: { on: string }; reasons?: string[]; locked?: boolean; onLockChange?: (locked: boolean) => void; }
export interface StatTileProps { label: string; value: string; hint?: string; tone?: 'success'|'warning'|'danger'; icon?: IconName; }
export interface BudgetGaugeProps { spent: number; budget: number; label?: string; }
export interface ToastProps { tone?: 'info'|'success'|'warning'|'danger'; title: string; actionLabel?: string; onAction?: () => void; onDismiss?: () => void; children?: any; }
export interface DrawerProps { open?: boolean; inline?: boolean; title: string; footer?: any; onClose?: () => void; children: any; }
export interface SkeletonProps { variant?: 'text'|'block'|'stat'; lines?: number; label?: string; }
