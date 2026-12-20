// Encje mają pola nazwane jak kolumny w bazie (snake_case), żeby odpowiedzi z FastAPI
// dało się używać bezpośrednio, bez warstwy mapowania. Identyfikatory to UUID, jak users.id.

export type MealType = 'breakfast' | 'lunch' | 'dinner';

export const MEAL_TYPE_LABELS: Record<MealType, string> = {
  breakfast: 'Śniadanie',
  lunch: 'Obiad',
  dinner: 'Kolacja',
};

export type ActivityLevel = 'sedentary' | 'light' | 'moderate' | 'active' | 'very_active';

export type Sex = 'male' | 'female' | 'other';

export const ACTIVITY_LABELS: Record<ActivityLevel, string> = {
  sedentary: 'Siedzący tryb życia',
  light: 'Niska aktywność',
  moderate: 'Umiarkowana aktywność',
  active: 'Wysoka aktywność',
  very_active: 'Bardzo wysoka aktywność',
};

export const SEX_LABELS: Record<Sex, string> = {
  male: 'Mężczyzna',
  female: 'Kobieta',
  other: 'Inna',
};

/** Treść POST /users (UserCreate w backend/schemas.py). */
export interface NewUser {
  name: string;
  surname: string;
  email: string;
  /** Data w formacie YYYY-MM-DD. */
  birth_date: string;
  weight_kg: number;
  height_cm: number;
  activity: ActivityLevel;
  sex: Sex;
}

/** Treść rejestracji (`POST /users`): profil i hasło (min. 8 znaków). */
export interface Registration extends NewUser {
  password: string;
}

/** Profil użytkownika (UserOut); BMI liczy baza. */
export interface User extends NewUser {
  id: string;
  bmi: number;
  created_at: string;
}

/** Odpowiedź rejestracji i logowania: token sesji i profil. */
export interface AuthSession {
  token: string;
  user: User;
}

/** Dzienny cel użytkownika; backend liczy go z profilu (`GET /auth/me/targets`). */
export interface DailyTargets {
  kcal: number;
  protein: number;
  fat: number;
  carbs: number;
}

export interface MealItem {
  id: string;
  meal_id: string;
  ingredient_name: string;
  weight_g: number;
  kcal: number;
  protein: number;
  fat: number;
  carbs: number;
  fiber: number;
}

export interface Meal {
  id: string;
  user_id: string;
  name: string;
  meal_type: MealType;
  /** Znacznik czasu ISO 8601. */
  eaten_at: string;
  total_kcal: number;
  total_protein: number;
  total_fat: number;
  total_carbs: number;
  total_fiber: number;
  raw_prompt: string | null;
  items: MealItem[];
}

/** Składnik w treści `POST /meals`; makra dotyczą podanej wagi. */
export type MealItemInput = Omit<MealItem, 'id' | 'meal_id'>;

/** Treść `POST /meals`; sumy `total_*` liczy backend ze składników. */
export interface MealInput {
  name: string;
  meal_type: MealType;
  /** ISO 8601 ze strefą czasową. */
  eaten_at: string;
  raw_prompt: string | null;
  items: MealItemInput[];
}

/** Szacunek LLM z `POST /meals/parse-ai`, do poprawienia przed zapisem. */
export interface MealEstimate {
  name: string;
  items: MealItemInput[];
}

export type ActivityType =
  'walking' | 'running' | 'cycling' | 'swimming' | 'strength' | 'yoga' | 'football' | 'other';

export const ACTIVITY_TYPE_LABELS: Record<ActivityType, string> = {
  walking: 'Spacer',
  running: 'Bieganie',
  cycling: 'Rower',
  swimming: 'Pływanie',
  strength: 'Trening siłowy',
  yoga: 'Joga',
  football: 'Piłka nożna',
  other: 'Inna aktywność',
};

/** Trening; codzienny ruch opisuje `User.activity` i jest już wliczony w cel. */
export interface Activity {
  id: string;
  user_id: string;
  activity_type: ActivityType;
  duration_min: number;
  kcal: number;
  /** Znacznik czasu ISO 8601. */
  performed_at: string;
}

/** Treść `POST /activities`; `performed_at` ze strefą czasową. */
export type ActivityInput = Omit<Activity, 'id' | 'user_id'>;

/** Szacowane spalanie przy wadze z profilu (`GET /activities/rates`). */
export interface ActivityRate {
  activity_type: ActivityType;
  kcal_per_min: number;
}

export type RecipeSource = 'kaggle' | 'user';
export type ProductSource = 'usda' | 'user';

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
}

export interface RecipeQuery {
  q?: string;
  category?: string;
  source?: RecipeSource;
  /** Tylko przepisy zalogowanego użytkownika. */
  mine?: boolean;
  page: number;
  limit: number;
}

export interface CategoryCount {
  category: string;
  count: number;
}

/** Makroskładniki na 1 porcję. */
export interface RecipeSummary {
  id: string;
  name: string;
  source: RecipeSource;
  /** Autor przepisu użytkownika; `null` dla katalogu. */
  user_id: string | null;
  category: string | null;
  servings: number;
  total_min: number | null;
  kcal: number;
  protein: number;
  fat: number;
  carbs: number;
  fiber: number;
}

/** Składnik przepisu; makra dotyczą podanej wagi, nie 100 g. */
export interface RecipeItem {
  product_id: string;
  product_name: string;
  weight_g: number;
  kcal: number;
  protein: number;
  fat: number;
  carbs: number;
  fiber: number;
}

export interface RecipeDetail extends RecipeSummary {
  category_path: string | null;
  prep_min: number | null;
  cook_min: number | null;
  ingredients_text: string[];
  directions: string;
  rating: number | null;
  source_url: string | null;
  items: RecipeItem[];
  /** Znaczniki czasu ISO 8601. */
  created_at: string;
  updated_at: string;
}

export interface RecipeItemInput {
  product_id: string;
  weight_g: number;
}

export interface RecipeInput {
  name: string;
  servings: number;
  category?: string | null;
  prep_min?: number | null;
  cook_min?: number | null;
  directions: string;
  items: RecipeItemInput[];
}

/** Wartości odżywcze na 100 g. */
export interface Product {
  id: string;
  name: string;
  name_en: string | null;
  source: ProductSource;
  kcal: number;
  protein: number;
  fat: number;
  carbs: number;
  fiber: number;
}

export interface ProductInput {
  name: string;
  kcal: number;
  protein: number;
  fat: number;
  carbs: number;
  fiber: number;
}
