import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Search, Store } from 'lucide-react';
import { api } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import RewardCard from '../../components/rewards/RewardCard';
import { EmptyState, LoadingSpinner, Pagination } from '../../components/ui';

export default function RewardsPreviewPage() {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [partners, setPartners] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [partnerId, setPartnerId] = useState('');
  const [page, setPage] = useState(1);

  useEffect(() => {
    api.get('/public/partners').then((d) => setPartners(d.items || [])).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    api
      .get('/public/rewards', { search, partner_id: partnerId, page, page_size: 8 })
      .then((d) => {
        setItems(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, partnerId, page]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
      <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-bold uppercase tracking-wider text-campusgreen-600">Rewards Preview</p>
          <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy-900">
            Student Discounts &amp; Partner Offers
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-600">
            Browse real vouchers available from partnered businesses around BRAC University. Sign in as a student to redeem with your points balance.
          </p>
        </div>
        <Link to={user?.role === 'student' ? '/student/rewards' : '/register'} className="btn-green shrink-0">
          {user?.role === 'student' ? 'Go to Marketplace' : 'Join to Redeem'}
        </Link>
      </div>

      <div className="card mb-6 grid grid-cols-1 gap-3 p-4 sm:grid-cols-3">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            placeholder="Search rewards or partner businesses..."
            className="input-field pl-9"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </div>
        <select
          className="input-field"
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
      </div>

      {loading ? (
        <LoadingSpinner label="Loading rewards..." />
      ) : items.length === 0 ? (
        <EmptyState
          icon={Store}
          title="No matching rewards"
          description="Try clearing your search or selecting another partner."
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {items.map((r) => (
              <RewardCard key={r.id} reward={r} previewOnly />
            ))}
          </div>
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
