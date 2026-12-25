import { Calendar, Gift, Package, Store } from 'lucide-react';
import { formatDate, formatPoints } from '../../utils/format';
import { Badge } from '../ui';

export default function RewardCard({ reward, userBalance, onRedeem, redeeming = false, previewOnly = false }) {
  const outOfStock = reward.available_quantity <= 0;
  const canAfford = userBalance === undefined || userBalance >= reward.required_points;

  return (
    <div className="card-hover flex h-full flex-col overflow-hidden">
      <div className="relative aspect-[16/9] w-full overflow-hidden bg-navy-900">
        {reward.image_url ? (
          <img
            src={reward.image_url}
            alt={reward.name}
            className="h-full w-full object-cover transition-transform duration-300 hover:scale-105"
          />
        ) : (
          <div className="flex h-full w-full items-center justify-center text-white/60">
            <Gift className="h-10 w-10" />
          </div>
        )}
        <div className="absolute right-3 top-3 flex items-center gap-1.5">
          <span className="rounded-full bg-white/95 px-2.5 py-1 text-xs font-extrabold text-navy-900 shadow-sm backdrop-blur">
            {formatPoints(reward.required_points)} pts
          </span>
        </div>
        {outOfStock && (
          <div className="absolute inset-0 flex items-center justify-center bg-navy-950/65">
            <span className="rounded-full bg-rose-600 px-3 py-1 text-xs font-bold uppercase tracking-wide text-white">
              Out of Stock
            </span>
          </div>
        )}
      </div>

      <div className="flex flex-1 flex-col p-5">
        <div className="mb-2 flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-skyaccent-700">
            <Store className="h-3.5 w-3.5" />
            {reward.partner?.name}
          </span>
          <Badge tone={reward.available_quantity <= 5 ? 'amber' : 'slate'}>
            <Package className="h-3 w-3" /> {reward.available_quantity} left
          </Badge>
        </div>

        <h3 className="text-base font-bold text-navy-900">{reward.name}</h3>
        <p className="mt-1.5 flex-1 text-sm text-slate-600 line-clamp-2">{reward.description}</p>

        <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1">
            <Calendar className="h-3.5 w-3.5 text-slate-400" />
            {reward.expiration_date ? `Expires ${formatDate(reward.expiration_date)}` : 'No expiry'}
          </span>
        </div>

        {!previewOnly && onRedeem && (
          <button
            onClick={() => onRedeem(reward)}
            disabled={outOfStock || !canAfford || redeeming}
            className={`mt-4 w-full ${outOfStock || !canAfford ? 'btn-secondary opacity-70' : 'btn-green'}`}
          >
            {outOfStock
              ? 'Out of Stock'
              : !canAfford
              ? `Need ${formatPoints(reward.required_points - userBalance)} more pts`
              : redeeming
              ? 'Redeeming...'
              : `Redeem for ${formatPoints(reward.required_points)} pts`}
          </button>
        )}
      </div>
    </div>
  );
}
