import { useParams, useNavigate } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'; // Assuming using react-query or just effects
import { useEffect, useState } from 'react';
import { getLead, updateLead, Lead } from '../api';
import LeadForm from '../components/LeadForm';

const LeadEdit = () => {
    const { id } = useParams<{ id: string }>();
    const navigate = useNavigate();
    const [lead, setLead] = useState<Lead | null>(null);
    const [loading, setLoading] = useState(true);

    const fetchLead = async (leadId: string) => {
        try {
            setLoading(true);
            const data = await getLead(parseInt(leadId, 10));
            setLead(data);
        } catch (error) {
            console.error("Failed to fetch lead", error);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => {
        if (id) fetchLead(id);
    }, [id]);

    const handleSave = async (data: Partial<Lead>, shouldCompile: boolean = false) => {
        if (!lead) return;

        let updateData = { ...data };
        if (shouldCompile) {
            updateData.status = 'fertig';
            // Backend will recalc score
        }

        await updateLead(lead.id, updateData);
        // If compiling, likely want to go back or stay? 
        // User requirement: "get to next or previous... info from before saves but does not compile"
        if (shouldCompile) {
            navigate('/');
        }
    };

    const handleNext = () => {
        if (lead?.next_id) {
            navigate(`/leads/${lead.next_id}`);
        }
    };

    const handlePrev = () => {
        if (lead?.prev_id) {
            navigate(`/leads/${lead.prev_id}`);
        }
    };

    if (loading) return <div className="p-8 text-center text-gray-500">Loading lead data...</div>;
    if (!lead) return <div className="p-8 text-center text-red-500">Lead not found.</div>;

    return (
        <div>
            <LeadForm
                lead={lead}
                onSave={handleSave}
                onNext={handleNext}
                onPrev={handlePrev}
                hasNext={!!lead.next_id}
                hasPrev={!!lead.prev_id}
            />
        </div>
    );
};

export default LeadEdit;
