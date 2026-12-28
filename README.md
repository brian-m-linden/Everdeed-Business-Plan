# Business Plans

Frappe Desk app for business planning, monthly forecasting, weekly cash management, budgets, reviews and Pitch Studio. When ERPNext is installed, owners can convert selected milestones and actions into ongoing or initiative Projects and Tasks. Manual planning remains available without ERPNext or AI.

## Install

From your Bench, replace SITE with the target site name.

```sh
bench get-app https://github.com/brian-m-linden/Everdeed-Business-Plan.git
bench --site SITE install-app business_plans
bench --site SITE migrate
```

For an existing installation, update the app checkout, install its new Python dependencies into the Bench environment, run the site migration and restart the workers. Test on a backup before upgrading production. The app is tested with Frappe 16.1.1 and ERPNext 16.0.0; ERPNext remains optional.

Assign **Pitch Author** to authors. Open a saved **Business Plan** and choose **Pitch Studio**. Administrators can configure AI under **Business Plans → Settings → AI Configuration**. AI is off by default.

- [Planning Desk, forecasting and upgrade guide](docs/planning.md)
- [Pitch Studio guide and deployment contract](docs/pitch-studio.md)
- [Product requirements and longer-term financial planning roadmap](docs/requirements.md)
