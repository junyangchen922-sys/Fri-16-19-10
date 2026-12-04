import {
  BookOpen,
  Dumbbell,
  Gamepad2,
  Lamp,
  Shirt,
  Smartphone,
  Sofa,
  Sparkles,
  Tag
} from 'lucide-react';

/**
 * Maps the category names the backend seeds to prototype rail icons. Unknown
 * categories fall back to a neutral tag so new seed data still renders.
 */
const ICONS: Record<string, typeof Tag> = {
  discover: Sparkles,
  books: BookOpen,
  clothing: Shirt,
  style: Shirt,
  electronics: Smartphone,
  tech: Smartphone,
  furniture: Sofa,
  home: Lamp,
  sports: Dumbbell,
  gaming: Gamepad2
};

export function CategoryIcon({ name, size = 16 }: { name: string; size?: number }) {
  const Icon = ICONS[name.trim().toLowerCase()] || Tag;
  return <Icon size={size} strokeWidth={1.8} aria-hidden="true" />;
}
