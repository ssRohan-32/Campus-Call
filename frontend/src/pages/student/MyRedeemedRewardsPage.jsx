import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Copy, Gift, Store, Calendar } from 'lucide-react';
import { api } from '../../api/client';
import { useToast } from '../../context/ToastContext';
import { Badge, EmptyState, LoadingSpinner, PageHeader, Pagination } from '../../components/ui';
import { formatDate, formatDateTime, formatPoints } from '../../utils/format';

export default function MyRedeemedRewardsPage() {
  const toast = useToast();
  const [items, setItems] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    api
      .get('/rewards/my-redemptions', { page, page_size: 10 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [page]);

  const copy = (code) => {
    navigator.clipboard?.writeText(code);
    toast.info(`Copied voucher code: ${code}`);
  };

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="My Vouchers"
        title="My Redeemed Rewards"
        subtitle="Show your unique CampusCall reference code along with your BRAC University ID at partner counters."
        actions={
          <Link to="/student/rewards" className="btn-primary">
            <Gift className="h-4 w-4" /> Browse More Rewards
          </Link>
        }
      />

      {loading ? (
        <LoadingSpinner label="Loading your vouchers..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Gift}
          title="No rewards redeemed yet"
          description="Complete approved campus tasks to accumulate points and claim partner vouchers."
          action={
            <Link to="/student/rewards" className="btn-green">
              Explore Rewards Marketplace
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
            {items.map((r) => (
              <div key={r.id} className="card overflow-hidden p-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-skyaccent-700">
                      <Store className="h-3.5 w-3.5" /> {r.partner_name}
                    </span>
                    <h3 className="mt-1 text-base font-bold text-navy-900">{r.reward_name}</h3>
                  </div>
                  <Badge tone={r.status === 'active' ? 'green' : 'slate'}>{r.status.toUpperCase()}</Badge>
                </div>

                <div className="mt-4 flex items-center justify-between rounded-xl border border-dashed border-skyaccent-300 bg-skyaccent-50 px-4 py-3">
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-wider text-skyaccent-700">
                      Redemption Reference
                    </p>
                    <p className="font-mono text-lg font-extrabold tracking-wider text-navy-900">
                      {r.redemption_code}
                    </p>
                  </div>
                  <button
                    onClick={() => copy(r.redemption_code)}
                    className="btn-secondary px-3 py-1.5 text-xs"
                  >
                    <Copy className="h-3.5 w-3.5" /> Copy
                  </button>
                </div>

                <div className="mt-3 flex flex-wrap justify-between gap-2 text-xs text-slate-500">
                  <span>Spent: <strong className="text-navy-900">{formatPoints(r.points_spent)} pts</strong></span>
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5" />
                    {r.expires_at ? `Expires ${formatDate(r.expires_at)}` : `Redeemed ${formatDateTime(r.redeemed_at)}`}
                  </span>
                </div>
                {r.terms_and_conditions && (
                  <p className="mt-2.5 border-t border-slate-100 pt-2.5 text-xs text-slate-500">
                    {r.terms_and_conditions}
                  </p>
                )}
              </div>
            ))}
          </div>
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
