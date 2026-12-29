import { z } from 'zod'

export const incidentFormSchema = z.object({
  category: z.enum(['landslide', 'road_blockage', 'rockfall', 'flooding', 'heavy_rainfall', 'road_damage']),
  severity: z.enum(['LOW', 'MODERATE', 'HIGH', 'CRITICAL']),
  title: z.string().trim().min(4, 'Title must be at least 4 characters').max(160),
  description: z.string().trim().min(10, 'Provide at least 10 characters of observation detail').max(2000),
  district_id: z.string().optional(),
  road_segment_id: z.string().optional(),
  location_label: z.string().max(200).optional(),
  lat: z.number().min(30.0, 'Latitude outside HP range').max(33.8, 'Latitude outside HP range'),
  lon: z.number().min(75.2, 'Longitude outside HP range').max(79.5, 'Longitude outside HP range'),
  observed_at: z.string().min(1, 'Observation time is required'),
  contact_preference: z.enum(['none', 'email', 'phone']),
  reporter_contact: z.string().max(120).optional(),
})

export const loginSchema = z.object({
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(1, 'Password is required'),
})

export const registerSchema = z.object({
  full_name: z.string().trim().min(2, 'Enter your full name').max(120),
  email: z.string().email('Enter a valid email address'),
  password: z.string().min(8, 'Password must be at least 8 characters').max(128),
  organization: z.string().max(120).optional(),
})

export type IncidentFormInput = z.infer<typeof incidentFormSchema>
