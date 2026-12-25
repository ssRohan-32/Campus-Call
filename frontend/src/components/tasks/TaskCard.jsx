import { Link } from 'react-router-dom';
import { Award, Clock, MapPin, Flag, ShieldCheck } from 'lucide-react';
import { LOCATION_LABELS } from '../../utils/constants';
import { formatDeadlineCountdown, formatPoints } from '../../utils/format';
import { Badge, TaskStatusBadge } from '../ui';

export default function TaskCard({ task, to, showStatus = false }) {
  const linkTo = to || `/student/tasks/${task.id}`;
  return (
    <Link to={linkTo} className="card-hover group flex h-full flex-col p-5">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone="navy">{task.category?.name || 'Campus Task'}</Badge>
          {task.category?.is_academic && (
            <Badge tone="sky">
              <ShieldCheck className="h-3 w-3" /> Learning Support
            </Badge>
          )}
          {task.is_flagged && (
            <Badge tone="rose">
              <Flag className="h-3 w-3" /> Flagged
            </Badge>
          )}
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-campusgreen-50 px-2.5 py-1 text-xs font-bold text-campusgreen-700 ring-1 ring-inset ring-campusgreen-200">
          <Award className="h-3.5 w-3.5" /> {formatPoints(task.reward_points)} pts
        </span>
      </div>

      <h3 className="text-base font-bold leading-snug text-navy-900 transition-colors group-hover:text-skyaccent-700 line-clamp-2">
        {task.title}
      </h3>
      <p className="mt-2 flex-1 text-sm leading-relaxed text-slate-600 line-clamp-3">
        {task.description}
      </p>

      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1.5 border-t border-slate-100 pt-3.5 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1">
          <MapPin className="h-3.5 w-3.5 text-slate-400" />
          <span className="truncate max-w-[160px]">
            {LOCATION_LABELS[task.location_type] || task.location_type} · {task.location_details}
          </span>
        </span>
        <span className="inline-flex items-center gap-1">
          <Clock className="h-3.5 w-3.5 text-slate-400" />
          {formatDeadlineCountdown(task.deadline)}
        </span>
      </div>

      <div className="mt-3 flex items-center justify-between gap-2 text-xs">
        <span className="text-slate-500 truncate">
          Posted by <span className="font-semibold text-slate-700">{task.creator?.full_name || 'Student'}</span>
        </span>
        {showStatus ? (
          <TaskStatusBadge status={task.status} />
        ) : (
          <span className="font-semibold text-skyaccent-600 group-hover:translate-x-0.5 transition-transform">
            View details →
          </span>
        )}
      </div>
    </Link>
  );
}
