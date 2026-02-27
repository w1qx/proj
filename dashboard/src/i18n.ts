import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import LanguageDetector from 'i18next-browser-languagedetector';

import en from './locales/en.json';
import ar from './locales/ar.json';

i18n
    .use(LanguageDetector)
    .use(initReactI18next)
    .init({
        resources: {
            en: { translation: en },
            ar: { translation: ar },
        },
        // You can set default language or allow detector to pick
        fallbackLng: 'en',
        interpolation: {
            escapeValue: false, // React already protects from XSS
        },
    });

// Automatically handle RTL changes when language switches
i18n.on('languageChanged', (lng) => {
    const isArabic = lng.startsWith('ar');
    document.documentElement.lang = isArabic ? 'ar' : 'en';
    document.documentElement.dir = isArabic ? 'rtl' : 'ltr';
});

export default i18n;
