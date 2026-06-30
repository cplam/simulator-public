import { test, expect } from '@playwright/test';

// This test validates the Plan tab three sub-views fetch the correct fields
// using the selected agent id.

test.describe('Agent Info Plan tab', () => {
  test.beforeEach(async ({ page }) => {
    await page.route('**/api/agent/**', async (route) => {
      const url = route.request().url();

      // list agents
      if (url.endsWith('/api/agent/') || url.endsWith('/api/agent')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({ data: [{ user_id: 7, name: 'Maya' }] }),
        });
      }

      // batch fields for initial profile
      if (url.includes('/api/agent/batch')) {
        return route.fulfill({
          status: 200,
          contentType: 'application/json',
          body: JSON.stringify({
            data: {
              agents: [
                {
                  id: 7,
                  fields: {
                    personality: ['calm'],
                    identity: 'Student',
                    hobbies: ['reading'],
                    habits: ['running'],
                    goals: ['graduate'],
                    current_position: [0, 0],
                    current_venue: { area: 'Road', facility: 'Road' },
                    relationships: {},
                    memory_stream: {},
                  },
                },
              ],
            },
          }),
        });
      }

      // single-field accessors used by PlanTab
      const sf = url.match(/\/api\/agent\/(\d+)\/(\w+)/);
      if (sf) {
        const [, idStr, field] = sf;
        if (field === 'todo') {
          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({ data: { user_id: Number(idStr), field, value: [{ name: 'Finish report' }, { name: 'Jogging' }] } }),
          });
        }
        if (field === 'daily_plan') {
          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({ data: { user_id: Number(idStr), field, value: [{ time: '08:00-09:00', activity: 'Breakfast' }, { time: '09:00-12:00', activity: 'Study' }] } }),
          });
        }
        if (field === 'weekly_plan') {
          return route.fulfill({
            status: 200,
            contentType: 'application/json',
            body: JSON.stringify({ data: { user_id: Number(idStr), field, value: [ { day: 'Monday', items: [{ activity: 'Work' }] }, { day: 'Tuesday', items: [{ activity: 'Exercise' }] } ] } }),
          });
        }
      }

      // default fallthrough
      return route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ data: {} }) });
    });
  });

  test('Switch Plan sub-views Todo/Daily/Weekly and see content', async ({ page }) => {
    await page.goto('http://localhost:5173/');

    // Open agents list and select agent
    await page.getByRole('button', { name: 'Open agents list' }).click();
    await page.getByText('Maya').first().click();

    // Go to Plan tab
    await page.getByRole('button', { name: 'Plan' }).click();

    // Todo list view
    await page.getByRole('button', { name: 'Todo List' }).click();
    await expect(page.getByText('Finish report')).toBeVisible();

    // Daily plan view
    await page.getByRole('button', { name: 'Daily Plan' }).click();
    await expect(page.getByText('Breakfast')).toBeVisible();

    // Weekly plan view
    await page.getByRole('button', { name: 'Weekly Plan' }).click();
    await expect(page.getByText('Monday')).toBeVisible();
    await expect(page.getByText('Work')).toBeVisible();
  });
});
