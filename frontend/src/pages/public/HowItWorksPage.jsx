import { Link } from 'react-router-dom';
import {
  FilePlus2,
  ShieldCheck,
  UserCheck,
  Upload,
  CheckCircle2,
  Gift,
  AlertTriangle,
} from 'lucide-react';

const STEPS = [
  { icon: FilePlus2, title: '1. Submit a Task', detail: 'Choose a category, describe what help you need, set reward points within policy bounds, add a campus/online location, deadline, and optional attachment.' },
  { icon: ShieldCheck, title: '2. Moderator Review', detail: 'Tasks enter Pending Approval. Moderators verify clarity, safety, and academic integrity before publishing the task as Open.' },
  { icon: UserCheck, title: '3. Peer Acceptance', detail: 'Another verified student accepts the task. Database locks guarantee only one student can hold a task at a time.' },
  { icon: Upload, title: '4. Submit Completion Proof', detail: 'Once completed, the assigned student submits notes, screenshots, documents, or links. The status moves to Pending Verification.' },
  { icon: CheckCircle2, title: '5. Verification & Point Credit', detail: 'A moderator inspects the proof. Once approved, the task becomes Completed and points are credited atomically exactly once.' },
  { icon: Gift, title: '6. Redeem Partner Rewards', detail: 'Exchange your available points balance for unique voucher codes from cafés, print shops, bookstores, and lifestyle partners.' },
];

export default function HowItWorksPage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="mb-10 max-w-2xl">
        <p className="text-xs font-bold uppercase tracking-wider text-skyaccent-600">Step-by-Step Guide</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
          How CampusCall Works
        </h1>
        <p className="mt-3 text-base text-slate-600">
          A clear, backend-enforced lifecycle keeps every task fair, transparent, and trustworthy for both students and partners.
        </p>
      </div>

      <div className="space-y-4">
        {STEPS.map((s) => (
          <div key={s.title} className="card flex flex-col gap-4 p-6 sm:flex-row sm:items-start">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-skyaccent-50 text-skyaccent-700">
              <s.icon className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-navy-900">{s.title}</h2>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-600">{s.detail}</p>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-8 rounded-2xl border border-amber-200 bg-amber-50 p-6">
        <div className="flex items-start gap-3">
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div>
            <h3 className="text-sm font-bold text-amber-900">Academic Integrity Reminder</h3>
            <p className="mt-1 text-sm text-amber-800">
              Academic tasks on CampusCall strictly support legitimate learning — such as peer tutoring,
              concept walkthroughs, note organization, and bibliography formatting. Asking anyone to complete
              graded exams, assignments, quizzes, or lab reports on your behalf is prohibited and rejected by moderators.
            </p>
          </div>
        </div>
      </div>

      <div className="mt-10 flex flex-wrap gap-3">
        <Link to="/register" className="btn-primary">Create Student Account</Link>
        <Link to="/rewards" className="btn-secondary">Preview Partner Rewards</Link>
      </div>
    </div>
  );
}
