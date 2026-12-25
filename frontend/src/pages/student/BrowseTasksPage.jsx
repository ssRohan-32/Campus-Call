import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { PlusCircle, Search, SlidersHorizontal, X } from 'lucide-react';
import { api } from '../../api/client';
import TaskCard from '../../components/tasks/TaskCard';
import { EmptyState, LoadingSpinner, PageHeader, Pagination } from '../../components/ui';

export default function BrowseTasksPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [categories, setCategories] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState(searchParams.get('search') || '');
  const [categoryId, setCategoryId] = useState(searchParams.get('category_id') || '');
  const [locationType, setLocationType] = useState(searchParams.get('location_type') || '');
  const [minPoints, setMinPoints] = useState('');
  const [sort, setSort] = useState('newest');
  const [page, setPage] = useState(1);

  useEffect(() => {
    api.get('/public/categories').then((d) => setCategories(d.items || [])).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    api
      .get('/tasks', {
        search,
        category_id: categoryId,
        location_type: locationType,
        min_points: minPoints,
        sort,
        page,
        page_size: 9,
      })
      .then((d) => {
        setTasks(d.items || []);
        setPagination(d.pagination);
      })
      .finally(() => setLoading(false));
  }, [search, categoryId, locationType, minPoints, sort, page]);

  const clearFilters = () => {
    setSearch('');
    setCategoryId('');
    setLocationType('');
    setMinPoints('');
    setSort('newest');
    setPage(1);
    setSearchParams({});
  };

  return (
    <div className="animate-fade-in">
      <PageHeader
        eyebrow="Task Marketplace"
        title="Browse Approved Campus Tasks"
        subtitle="Only moderator-approved Open tasks are listed here. Accept a task to start earning reward points."
        actions={
          <Link to="/student/tasks/create" className="btn-primary">
            <PlusCircle className="h-4 w-4" /> Create Task
          </Link>
        }
      />

      <div className="card mb-6 p-4">
        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="relative md:col-span-4">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              className="input-field pl-9"
              placeholder="Search title, description, location..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <select
            className="input-field md:col-span-3"
            value={categoryId}
            onChange={(e) => {
              setCategoryId(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>

          <select
            className="input-field md:col-span-2"
            value={locationType}
            onChange={(e) => {
              setLocationType(e.target.value);
              setPage(1);
            }}
          >
            <option value="">Any Location</option>
            <option value="campus">On Campus</option>
            <option value="online">Online</option>
            <option value="hybrid">Hybrid</option>
          </select>

          <select
            className="input-field md:col-span-2"
            value={sort}
            onChange={(e) => {
              setSort(e.target.value);
              setPage(1);
            }}
          >
            <option value="newest">Newest First</option>
            <option value="points_desc">Highest Points</option>
            <option value="points_asc">Lowest Points</option>
            <option value="deadline_asc">Soonest Deadline</option>
          </select>

          <button
            type="button"
            onClick={clearFilters}
            className="btn-secondary px-3 md:col-span-1"
            title="Clear filters"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
          <span className="inline-flex items-center gap-1 font-semibold">
            <SlidersHorizontal className="h-3.5 w-3.5" /> Minimum points:
          </span>
          {['', '50', '100', '150'].map((val) => (
            <button
              key={val || 'all'}
              type="button"
              onClick={() => {
                setMinPoints(val);
                setPage(1);
              }}
              className={`rounded-full px-3 py-1 font-semibold transition ${
                minPoints === val
                  ? 'bg-navy-800 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {val ? `${val}+ pts` : 'Any'}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <LoadingSpinner label="Searching open tasks..." />
      ) : tasks.length === 0 ? (
        <EmptyState
          title="No open tasks matched your filters"
          description="Try broadening your search criteria or post a new task for fellow students."
          action={
            <button onClick={clearFilters} className="btn-secondary">
              Reset Filters
            </button>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
            {tasks.map((task) => (
              <TaskCard key={task.id} task={task} showStatus />
            ))}
          </div>
          <Pagination pagination={pagination} onPageChange={setPage} />
        </>
      )}
    </div>
  );
}
