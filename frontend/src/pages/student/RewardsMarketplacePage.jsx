import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Award, CheckCircle2, Copy, Search, Ticket } from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import RewardCard from '../../components/rewards/RewardCard';
import {
  EmptyState,
  LoadingSpinner,
  Modal,
  PageHeader,
  Pagination,
} from '../../components/ui';
import { formatDate, formatPoints } from '../../utils/format';

export default function RewardsMarketplacePage() {
  const { user, refreshMe, refreshUnread } = useAuth();
  const toast = useToast();

  const [items, setItems] = useState([]);
  const [partners, setPartners] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [partnerId, setPartnerId] = useState('');
  const [inStock, setInStock] = useState(false);
  const [sort, setSort] = useState('featured');
  const [page, setPage] = useState(1);

  const [selected, setSelected] = useState(null);
  const [redeeming, setRedeeming] = useState(false);
  const [receipt, setReceipt] = useState(null);

  const balance = user?.profile?.points_balance ?? 0;

  const loadRewards = useCallback(() => {
    setLoading(true);
    api
      .get('/rewards', {
        search,
        partner_id: partnerId,
        in_stock: inStock ? 'true' : '',
        sort,
        page,
        page_size: 8,
      })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, partnerId, inStock, sort, page]);

  useEffect(() => {
    api.get('/public/partners').then((d) => setPartners(d.items || [])).catch(() => {});
  }, []);

  useEffect(() => {
    loadRewards();
  }, [loadRewards]);

  const confirmRedeem = async () => {
    if (!selected) return;
    setRedeeming(true);
    try {
      const res = await api.post(`/rewards/${selected.id}/redeem`);
      setSelected(null);
      setReceipt(res);
      await refreshMe();
      refreshUnread();
      loadRewards();
      toast.success(`Redeemed! Code: ${res.redemption.redemption_code}`);
    } catch (err) {
      toast.error(err.message);
      setSelected(null);
    } finally {
      setRedeeming(false);
    }
  };

  const copyCode = (code) => {
    navigator.clipboard?.writeText(code);
    toast.info(`Copied code ${code}`);
  };

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Rewards Marketplace"
        title="Redeem Your Reward Points"
        subtitle="Exchange earned points for vouchers and discounts from BRAC University area partners."
        actions={
          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-xl bg-campusgreen-50 px-4 py-2 text-sm font-extrabold text-campusgreen-700 ring-1 ring-inset ring-campusgreen-200">
              <Award className="h-4 w-4" /> Balance: {formatPoints(balance)} pts
            </span>
            <Link to="/student/rewards/my" className="btn-secondary">
              <Ticket className="h-4 w-4" /> My Redemptions
            </Link>
          </div>
        }
      />

      <div className="card mb-6 grid grid-cols-1 gap-3 p-4 md:grid-cols-12">
        <div className="relative md:col-span-5">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input-field pl-9"
            placeholder="Search vouchers, cafés, bookstores..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field md:col-span-3"
          value={partnerId}
          onChange={(e) => {
            setPartnerId(e.target.value);
            setPage(1);
          }}
        >
          <option value="">All Partners</option>
          {partners.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>
        <select
          className="input-field md:col-span-2"
          value={sort}
          onChange={(e) => setSort(e.target.value)}
        >
          <option value="featured">Featured</option>
          <option value="points_asc">Lowest Points</option>
          <option value="points_desc">Highest Points</option>
          <option value="expiring_soon">Expiring Soon</option>
        </select>
        <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 md:col-span-2">
          <input
            type="checkbox"
            checked={inStock}
            onChange={(e) => {
              setInStock(e.target.checked);
              setPage(1);
            }}
            className="rounded border-slate-300 text-navy-800"
          />
          In Stock Only
        </label>
      </div>

      {loading ? (
        <LoadingSpinner label="Loading rewards..." />
      ) : items.length === 0 ? (
        <EmptyState title="No rewards found" description="Try clearing filters to view all active partner offers." />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {items.map((r) => (
              <RewardCard
                key={r.id}
                reward={r}
                userBalance={balance}
                onRedeem={(rw) => setSelected(rw)}
              />
            ))}
          </div>
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}

      {/* Confirm Redemption Modal */}
      <Modal
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        title="Confirm Reward Redemption"
        size="sm"
      >
        {selected && (
          <div>
            <p className="text-sm font-bold text-navy-900">{selected.name}</p>
            <p className="text-xs font-semibold text-skyaccent-700">{selected.partner?.name}</p>
            <div className="mt-4 space-y-2 rounded-xl bg-slate-50 p-4 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-500">Current Balance</span>
                <span className="font-bold text-navy-900">{formatPoints(balance)} pts</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-500">Reward Cost</span>
                <span className="font-bold text-rose-600">−{formatPoints(selected.required_points)} pts</span>
              </div>
              <div className="flex justify-between border-t border-slate-200 pt-2">
                <span className="font-semibold text-slate-700">Remaining Balance</span>
                <span className="font-extrabold text-campusgreen-700">
                  {formatPoints(balance - selected.required_points)} pts
                </span>
              </div>
            </div>
            {selected.terms_and_conditions && (
              <p className="mt-3 text-xs text-slate-500">
                <strong>Terms:</strong> {selected.terms_and_conditions}
              </p>
            )}
            <div className="mt-6 flex justify-end gap-2">
              <button onClick={() => setSelected(null)} className="btn-secondary" disabled={redeeming}>
                Cancel
              </button>
              <button onClick={confirmRedeem} className="btn-green" disabled={redeeming}>
                {redeeming ? 'Processing...' : 'Confirm Redeem'}
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Receipt Modal */}
      <Modal
        open={Boolean(receipt)}
        onClose={() => setReceipt(null)}
        title="Redemption Confirmed!"
        size="sm"
      >
        {receipt && (
          <div className="text-center">
            <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-campusgreen-50 text-campusgreen-600">
              <CheckCircle2 className="h-8 w-8" />
            </div>
            <p className="text-base font-bold text-navy-900">{receipt.redemption.reward_name}</p>
            <p className="text-xs text-slate-500">{receipt.redemption.partner_name}</p>

            <div className="my-5 rounded-2xl border-2 border-dashed border-skyaccent-300 bg-skyaccent-50 p-4">
              <p className="text-[11px] font-bold uppercase tracking-widest text-skyaccent-700">
                Your Voucher Code
              </p>
              <div className="mt-1 flex items-center justify-center gap-2">
                <span className="font-mono text-2xl font-extrabold tracking-wider text-navy-900">
                  {receipt.redemption.redemption_code}
                </span>
                <button
                  onClick={() => copyCode(receipt.redemption.redemption_code)}
                  className="rounded-lg p-1.5 text-skyaccent-700 hover:bg-skyaccent-100"
                  aria-label="Copy redemption code"
                >
                  <Copy className="h-4 w-4" />
                </button>
              </div>
              {receipt.redemption.expires_at && (
                <p className="mt-1 text-xs text-slate-500">
                  Valid until {formatDate(receipt.redemption.expires_at)}
                </p>
              )}
            </div>

            <p className="text-xs text-slate-500">
              New Balance: <strong className="text-navy-900">{formatPoints(receipt.new_points_balance)} pts</strong>
            </p>
            <div className="mt-5 flex justify-center gap-2">
              <Link to="/student/rewards/my" className="btn-primary" onClick={() => setReceipt(null)}>
                View My Redemptions
              </Link>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
