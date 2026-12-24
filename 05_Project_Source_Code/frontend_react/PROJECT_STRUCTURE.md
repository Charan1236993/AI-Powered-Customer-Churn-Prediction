# React Frontend Project Structure

This document explains the folder and file layout inside `05_Project_Source_Code/frontend_react/`.

## Folder Tree

```text
src/
├── assets/
├── components/
│   ├── common/
│   └── layout/
├── pages/
├── services/
├── hooks/
├── context/
├── types/
├── utils/
├── App.tsx
├── App.css
├── index.css
└── main.tsx
```

Empty folders include a `.gitkeep` file so Git keeps the folders in the repository.

---

## Purpose of Each Folder

- **`src/assets/`**  
  Stores images, logos, icons, and other static assets imported directly by React components. (Currently holds the starter files `hero.png`, `react.svg`, and `vite.svg`.)

- **`src/components/common/`**  
  Holds small, reusable UI building blocks shared across multiple screens (for example: buttons, cards, status badges, tables, loading indicators, error banners, and form inputs).

- **`src/components/layout/`**  
  Holds shared page layout pieces such as the main app shell, navigation sidebar, top header bar, and role-based menu wrapper.

- **`src/pages/`**  
  Holds full application screens, each representing one view in the system (such as Login, Manager Dashboard, Analytics, Model Performance, Customer Upload, Single Prediction, Batch Prediction, Prediction Results, Prediction History, User Administration, and Audit Records).

- **`src/services/`**  
  Holds all code that communicates with the existing FastAPI backend over HTTP REST APIs (login, logout, uploads, predictions, history, dashboard summary, model metrics, user administration, audit logs, and future backend-mediated Ollama endpoints).

- **`src/hooks/`**  
  Holds custom reusable React hooks (for example, helpers for reading authentication state, pagination, or API loading/error state).

- **`src/context/`**  
  Holds shared React Context providers for app-wide state — primarily the future authentication context that stores the logged-in user profile, role, and JWT token state (plus login/logout actions).

- **`src/types/`**  
  Holds TypeScript interfaces and type definitions matching the FastAPI request and response shapes (user roles, customer input features, prediction results, SHAP factors, batch upload summaries, dashboard analytics, model metrics, and audit log records).

- **`src/utils/`**  
  Holds small, pure helper functions (for example: formatting percentages and dates, validating file sizes/extensions before upload, mapping display labels, and sanitizing error messages).

---

## Starter Entry Files

- **`src/main.tsx`**  
  The entry point of the React app. It imports global CSS (`index.css`), finds the `<div id="root">` element in `index.html`, and renders `<App />` inside React `<StrictMode>`.

- **`src/App.tsx`**  
  The root component of the application. Right now it still contains the default Vite starter screen. Later, it will hold the router, top-level context providers, and shared layout wrapper.

- **`src/index.css` vs. `src/App.css`**
  - **`src/index.css`** is imported in `main.tsx` and defines **global** styles for the whole app: color and font variables, light/dark color-scheme rules, `#root` layout, `body`, headings (`h1`, `h2`), paragraphs (`p`), and inline `code`.
  - **`src/App.css`** is imported in `App.tsx` and defines **component-level** styles specifically for the starter `App` screen (such as `.hero`, `.counter`, `#center`, `#next-steps`, `#docs`, and `#spacer`).

---

## Where Future Features Will Belong

| Future Feature | Recommended Location |
| :--- | :--- |
| **Login screen** | `src/pages/` |
| **Manager Dashboard & Analytics screens** | `src/pages/` (with reusable KPI/chart cards in `src/components/common/`) |
| **Customer Upload & Batch Validation/Results screens** | `src/pages/` (with file/validation helper checks in `src/utils/`) |
| **Single Prediction & Prediction Results screens** | `src/pages/` |
| **SHAP explanation table / contribution display** | `src/components/common/` (reused across Single Prediction, Batch Results, and History) |
| **User Administration & Audit Records screens** | `src/pages/` |
| **Sidebar, header, protected layout shell** | `src/components/layout/` |
| **FastAPI HTTP calls & error handling** | `src/services/` |
| **Authentication state (user, role, JWT, logout)** | `src/context/` (with helper hook in `src/hooks/`) |
| **API request/response TypeScript types** | `src/types/` |
| **Formatting & validation helpers** | `src/utils/` |

---

## Note

The existing Streamlit frontend (`05_Project_Source_Code/frontend/`), FastAPI backend (`05_Project_Source_Code/backend/`), ML/SHAP pipeline (`05_Project_Source_Code/ml/`), and SQLite database (`05_Project_Source_Code/database/`) are unchanged.
