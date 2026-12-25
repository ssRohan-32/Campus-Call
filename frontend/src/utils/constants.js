export const ROLES = {
  STUDENT: 'student',
  MODERATOR: 'moderator',
  SUPERADMIN: 'superadmin',
};

export const TASK_STATUS_META = {
  pending_approval: { label: 'Pending Approval', bg: 'bg-amber-50', text: 'text-amber-700', ring: 'ring-amber-200', dot: 'bg-amber-500' },
  rejected: { label: 'Rejected', bg: 'bg-rose-50', text: 'text-rose-700', ring: 'ring-rose-200', dot: 'bg-rose-500' },
  open: { label: 'Open', bg: 'bg-skyaccent-50', text: 'text-skyaccent-700', ring: 'ring-skyaccent-200', dot: 'bg-skyaccent-500' },
  in_progress: { label: 'In Progress', bg: 'bg-indigo-50', text: 'text-indigo-700', ring: 'ring-indigo-200', dot: 'bg-indigo-500' },
  pending_verification: { label: 'Pending Verification', bg: 'bg-purple-50', text: 'text-purple-700', ring: 'ring-purple-200', dot: 'bg-purple-500' },
  completed: { label: 'Completed', bg: 'bg-campusgreen-50', text: 'text-campusgreen-700', ring: 'ring-campusgreen-200', dot: 'bg-campusgreen-500' },
  cancelled: { label: 'Cancelled', bg: 'bg-slate-100', text: 'text-slate-600', ring: 'ring-slate-200', dot: 'bg-slate-400' },
};

export const LOCATION_LABELS = {
  campus: 'On Campus',
  online: 'Online',
  hybrid: 'Hybrid',
};

export const REPORT_REASONS = [
  { value: 'academic_dishonesty', label: 'Academic Dishonesty (Graded Work)' },
  { value: 'inappropriate', label: 'Inappropriate Content' },
  { value: 'spam', label: 'Spam or Duplicate Posting' },
  { value: 'misleading', label: 'Misleading Details or Points' },
  { value: 'safety', label: 'Safety or Conduct Concern' },
  { value: 'other', label: 'Other Policy Issue' },
];

export const BRACU_DEPARTMENTS = [
  'Computer Science & Engineering',
  'Electrical & Electronic Engineering',
  'BRAC Business School',
  'Architecture',
  'Economics & Social Sciences',
  'English & Humanities',
  'Mathematics & Natural Sciences',
  'Pharmacy',
  'School of Law',
];

export const DEMO_ACCOUNTS = [
  { role: 'Student', email: 'rafiq.ahmed@g.bracu.ac.bd', pass: 'Student@123', note: '320 pts • Rafiq Ahmed' },
  { role: 'Moderator', email: 'moderator@campuscall.bracu.ac.bd', pass: 'Mod@12345', note: 'Farhana Rahman' },
  { role: 'SuperAdmin', email: 'admin@campuscall.bracu.ac.bd', pass: 'Admin@1234', note: 'Dr. Mahmudul Hasan' },
];

export const TRANSACTION_LABELS = {
  task_reward: { label: 'Task Reward', color: 'text-campusgreen-700 bg-campusgreen-50 ring-campusgreen-200' },
  reward_redemption: { label: 'Reward Redeemed', color: 'text-rose-700 bg-rose-50 ring-rose-200' },
  admin_adjustment: { label: 'Admin Adjustment', color: 'text-skyaccent-700 bg-skyaccent-50 ring-skyaccent-200' },
  bonus: { label: 'Bonus', color: 'text-indigo-700 bg-indigo-50 ring-indigo-200' },
  refund: { label: 'Refund', color: 'text-amber-700 bg-amber-50 ring-amber-200' },
};
