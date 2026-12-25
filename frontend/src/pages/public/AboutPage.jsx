import { Link } from 'react-router-dom';
import { ShieldCheck, Users, Award, Compass } from 'lucide-react';

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-5xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="mb-10">
        <p className="text-xs font-bold uppercase tracking-wider text-skyaccent-600">About CampusCall</p>
        <h1 className="mt-1 text-3xl font-extrabold tracking-tight text-navy-900 sm:text-4xl">
          A trusted task-sharing economy for BRAC University
        </h1>
        <p className="mt-4 text-base leading-relaxed text-slate-600">
          CampusCall was designed exclusively for BRAC University students at Merul Badda to make
          peer collaboration easier, safer, and more rewarding. Whether you need a quick concept
          walkthrough before midterms, help running a club registration desk, or support recovering a
          lost water bottle on the 8th floor, CampusCall turns everyday campus help into recognized
          community points.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
        {[
          {
            icon: ShieldCheck,
            title: 'Moderated by Design',
            body: 'No task appears publicly until a CampusCall moderator checks it against safety rules and BRAC University academic integrity expectations.',
          },
          {
            icon: Award,
            title: 'Meaningful Student Rewards',
            body: 'Points are never just a badge. Partnered cafés, bookstores, print shops, and tech vendors turn your earned balance into real campus savings.',
          },
          {
            icon: Users,
            title: 'Built Around Integrity',
            body: 'Peer tutoring and study assistance are strictly for conceptual learning, note organization, and practice guidance — never completing assessed work for others.',
          },
          {
            icon: Compass,
            title: 'Transparent & Auditable',
            body: 'Every task status change, completion verification, point credit, and voucher redemption is tracked in a real PostgreSQL ledger.',
          },
        ].map((item) => (
          <div key={item.title} className="card p-6">
            <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-navy-50 text-navy-800">
              <item.icon className="h-5 w-5" />
            </div>
            <h2 className="text-lg font-bold text-navy-900">{item.title}</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-600">{item.body}</p>
          </div>
        ))}
      </div>

      <div className="mt-10 card bg-navy-900 p-8 text-white">
        <h2 className="text-xl font-bold">Want to collaborate or become a local partner?</h2>
        <p className="mt-2 max-w-2xl text-sm text-slate-300">
          Student clubs, faculty advisors, and nearby businesses around Merul Badda and Mohakhali can
          reach out through our contact form to list approved vouchers or support campus drives.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link to="/contact" className="btn-accent">Contact the Team</Link>
          <Link to="/register" className="btn-secondary border-white/20 bg-white/10 text-white hover:bg-white/20">
            Register as a Student
          </Link>
        </div>
      </div>
    </div>
  );
}
