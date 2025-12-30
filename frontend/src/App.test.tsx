import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { vi, describe, it, expect } from 'vitest';
import LeadList from './pages/LeadList';
import LeadForm from './components/LeadForm';
import { BrowserRouter } from 'react-router-dom';
import * as apiModule from './api';

// Mock API
vi.mock('./api', () => ({
    api: {
        get: vi.fn(),
        patch: vi.fn(),
    },
}));

describe('Frontend Tests', () => {
    it('renders leads table', async () => {
        const mockLeads = [
            { id: 1, name: 'Test Corp', lat: 50, lon: 10, status: 'offen', score: 0 }
        ];
        (apiModule.api.get as any).mockResolvedValue({ data: mockLeads });

        render(
            <BrowserRouter>
                <LeadList />
            </BrowserRouter>
        );

        expect(screen.getByText(/Lead Management/i)).toBeInTheDocument();

        await waitFor(() => {
            expect(screen.getByText('Test Corp')).toBeInTheDocument();
        });
    });

    it('edit form saves and updates ui', async () => {
        const mockLead: any = {
            id: 1, name: 'Test Corp', lat: 50, lon: 10,
            status: 'offen', score: 0,
            substation_proximity: null,
            pv_existing: 'unklar'
        };
        const onSave = vi.fn().mockResolvedValue(undefined);

        render(<LeadForm lead={mockLead} onSave={onSave} />);

        // Fill form
        fireEvent.change(screen.getByLabelText(/Phone/i), { target: { value: '123' } });
        fireEvent.change(screen.getByLabelText(/Solar Potential/i), { target: { value: '100' } });

        // Save
        fireEvent.click(screen.getByText(/Save Changes/i));

        await waitFor(() => {
            expect(onSave).toHaveBeenCalledWith(expect.objectContaining({
                phone: '123',
                solar_potential_kwh_per_kwp: '100' // Note: inputs usually string, might need parsing in component or backend handles it. 
            }));
        });
    });
});
