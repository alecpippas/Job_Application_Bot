/* 

This file defines the layout of the app, including the sidebar and main content area.
It is used to navigate between the different pages of the app.
*/

import { NavLink, Outlet } from "react-router-dom";

const links = [
  ["/", "Overview"],
  ["/profile", "Profile"],
  ["/preferences", "Job preferences"],
  ["/resumes", "Resumes"],
  ["/answer-bank", "Answer bank"],
  ["/cover-letters", "Cover letters"],
  ["/discovery", "Discovery"],
  ["/jobs", "Jobs"],
  ["/applications", "Applications"],
  ["/runs", "Runs"],
  ["/manual-tasks", "Manual tasks"],
] as const;

export function AppLayout() {
  return (
    <div className="app-shell">
      <nav className="sidebar" aria-label="Primary">
        <h1>Job Bot Console</h1>
        {links.map(([to, label]) => (
          <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>
            {label}
          </NavLink>
        ))}
      </nav>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
