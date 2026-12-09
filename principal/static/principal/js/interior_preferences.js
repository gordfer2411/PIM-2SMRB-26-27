(function () {
  const translations = {
    es: {
      'title.panel': 'Inicio — Pachangón',
      'title.campos': 'Campos — Pachangón',
      'title.partidos': 'Partidos — Pachangón',
      'title.mis_partidos': 'Mis partidos — Pachangón',
      'title.mis_equipos': 'Mis equipos — Pachangón',
      'title.perfil': 'Mi perfil — Pachangón',
      'title.ajustes': 'Ajustes — Pachangón',
      'brand.home': 'Pachangón — Inicio',
      'nav.label': 'Navegación principal',
      'nav.home': 'Inicio',
      'nav.fields': 'Campos',
      'nav.matches': 'Partidos',
      'nav.myMatches': 'Mis partidos',
      'nav.myTeams': 'Mis equipos',
      'nav.admin': 'Administración',
      'nav.settings': 'Ajustes',
      'profile.link': 'Mi perfil',
      'language.label': 'Idioma',
      'language.application': 'Idioma de la aplicación',
      'language.spanish': 'Español',
      'language.english': 'English',
      'theme.choose': 'Apariencia',
      'theme.lightMode': 'Modo claro',
      'theme.darkMode': 'Modo oscuro',
      'theme.switchDark': 'Modo oscuro',
      'theme.switchLight': 'Modo claro',
      'auth.logout': 'Cerrar sesión',
      'home.community': 'Tu comunidad de fútbol',
      'home.greeting': 'Hola,',
      'home.description': 'Encuentra un campo o descubre partidos para volver a la cancha.',
      'search.fields': 'Buscar campos',
      'search.homePlaceholder': 'Busca por campo o zona',
      'search.fieldsPlaceholder': 'Busca por nombre o zona',
      'search.submit': 'Buscar campos',
      'home.explore': 'Explora Pachangón',
      'home.quickLinks': 'Accesos rápidos',
      'home.quickFields': 'Campos',
      'home.quickFieldsDescription': 'Explora las fichas de demostración.',
      'home.quickMatches': 'Partidos',
      'home.quickMatchesDescription': 'Consulta los ejemplos disponibles.',
      'home.quickMyMatches': 'Mis partidos',
      'home.quickMyMatchesDescription': 'Revisa tu actividad.',
      'home.quickTeams': 'Mis equipos',
      'home.quickTeamsDescription': 'Accede a tus equipos guardados.',
      'home.quickProfile': 'Mi perfil',
      'home.quickProfileDescription': 'Consulta la información de tu cuenta.',
      'home.quickSettings': 'Ajustes',
      'home.quickSettingsDescription': 'Personaliza las opciones visuales.',
      'home.nearby': 'Explora cerca de ti',
      'home.featuredFields': 'Campos destacados',
      'common.sampleContent': 'Contenido de muestra',
      'field.featured': 'Destacado',
      'field.price': 'Desde {amount} €/hora',
      'search.noFields': 'No encontramos campos que coincidan con tu búsqueda.',
      'home.joinGame': 'Únete al juego',
      'home.availableMatches': 'Partidos disponibles',
      'home.realMatchesSoon': 'Próximamente conectados a partidos reales',
      'match.today': 'Hoy · {time}',
      'match.tomorrow': 'Mañana · {time}',
      'match.spots': '{count} plazas disponibles',
      'fields.eyebrow': 'Encuentra tu cancha',
      'fields.title': 'Campos de fútbol',
      'fields.demoData': 'Datos de demostración',
      'fields.sample': 'Muestra',
      'fields.featuresPending': 'Características y disponibilidad no verificadas.',
      'fields.empty': 'No hay campos de demostración disponibles.',
      'matches.eyebrow': 'Únete al juego',
      'matches.title': 'Partidos disponibles',
      'matches.demoContent': 'Contenido de demostración',
      'matches.visualOnly': 'Ejemplo visual; no admite inscripciones ni reservas.',
      'matches.view': 'Consultar partido',
      'matches.empty': 'No hay partidos de demostración disponibles.',
      'myMatches.activity': 'Tu actividad',
      'myMatches.title': 'Mis partidos',
      'myMatches.description': 'Aquí aparecerán los partidos asociados a tu cuenta cuando esta función esté conectada.',
      'myMatches.upcoming': 'Próximos partidos',
      'myMatches.previous': 'Partidos anteriores',
      'myMatches.status': 'Estado',
      'myMatches.noUpcoming': 'Todavía no tienes próximos partidos.',
      'myMatches.noRegistrations': 'No hay inscripciones reales conectadas.',
      'myMatches.noPrevious': 'Todavía no hay partidos anteriores.',
      'myMatches.noHistory': 'El historial se mostrará cuando exista información real.',
      'myTeams.community': 'Tu comunidad',
      'myTeams.title': 'Mis equipos',
      'myTeams.description': 'Consulta aquí los equipos que guardes en Pachangón.',
      'myTeams.emptyTitle': 'Aún no tienes equipos guardados',
      'myTeams.emptyDescription': 'La gestión de equipos todavía no está conectada.',
      'profile.account': 'Tu cuenta',
      'profile.title': 'Mi perfil',
      'profile.name': 'Nombre',
      'profile.email': 'Correo',
      'profile.created': 'Cuenta creada',
      'profile.notSpecified': 'No indicado',
      'profile.activity': 'Tu actividad',
      'profile.demoStats': 'Estadísticas de demostración',
      'profile.demoDisclaimer': 'Estas cifras son ejemplos visuales y no representan datos reales de tu cuenta.',
      'profile.gamesPlayed': 'Partidos jugados',
      'profile.rating': 'Valoración',
      'profile.attendance': 'Asistencia',
      'settings.eyebrow': 'Personaliza tu experiencia',
      'settings.title': 'Ajustes',
      'settings.description': 'Las preferencias visuales se guardan en este navegador.',
      'settings.language': 'Idioma',
      'settings.appearance': 'Apariencia',
      'settings.theme': 'Tema visual',
      'settings.light': 'Claro',
      'settings.dark': 'Oscuro',
      'settings.system': 'Usar preferencia del dispositivo',
      'settings.notifications': 'Notificaciones',
      'settings.activityAlerts': 'Avisos de actividad',
      'settings.news': 'Novedades de Pachangón',
      'messages.loginSuccess': '¡Has iniciado sesión correctamente!',
      'messages.logoutSuccess': 'Has cerrado sesión correctamente.',
      'messages.verificationSent': 'Te enviamos un correo para verificar tu cuenta.',
      'messages.emailFailure': 'No se pudo enviar el correo. Puedes solicitar otro.',
      'messages.verifyBeforeLogin': 'Debes verificar tu correo antes de iniciar sesión.'
    },
    en: {
      'title.panel': 'Home — Pachangón',
      'title.campos': 'Fields — Pachangón',
      'title.partidos': 'Matches — Pachangón',
      'title.mis_partidos': 'My matches — Pachangón',
      'title.mis_equipos': 'My teams — Pachangón',
      'title.perfil': 'My profile — Pachangón',
      'title.ajustes': 'Settings — Pachangón',
      'brand.home': 'Pachangón — Home',
      'nav.label': 'Main navigation',
      'nav.home': 'Home',
      'nav.fields': 'Fields',
      'nav.matches': 'Matches',
      'nav.myMatches': 'My matches',
      'nav.myTeams': 'My teams',
      'nav.admin': 'Administration',
      'nav.settings': 'Settings',
      'profile.link': 'My profile',
      'language.label': 'Language',
      'language.application': 'Application language',
      'language.spanish': 'Spanish',
      'language.english': 'English',
      'theme.choose': 'Appearance',
      'theme.lightMode': 'Light mode',
      'theme.darkMode': 'Dark mode',
      'theme.switchDark': 'Dark mode',
      'theme.switchLight': 'Light mode',
      'auth.logout': 'Log out',
      'home.community': 'Your football community',
      'home.greeting': 'Hello,',
      'home.description': 'Find a pitch or discover matches and get back on the field.',
      'search.fields': 'Search fields',
      'search.homePlaceholder': 'Search by field or area',
      'search.fieldsPlaceholder': 'Search by name or area',
      'search.submit': 'Search fields',
      'home.explore': 'Explore Pachangón',
      'home.quickLinks': 'Quick links',
      'home.quickFields': 'Fields',
      'home.quickFieldsDescription': 'Browse the demonstration listings.',
      'home.quickMatches': 'Matches',
      'home.quickMatchesDescription': 'Browse the available examples.',
      'home.quickMyMatches': 'My matches',
      'home.quickMyMatchesDescription': 'Review your activity.',
      'home.quickTeams': 'My teams',
      'home.quickTeamsDescription': 'Access your saved teams.',
      'home.quickProfile': 'My profile',
      'home.quickProfileDescription': 'View your account information.',
      'home.quickSettings': 'Settings',
      'home.quickSettingsDescription': 'Customize visual preferences.',
      'home.nearby': 'Explore nearby',
      'home.featuredFields': 'Featured fields',
      'common.sampleContent': 'Sample content',
      'field.featured': 'Featured',
      'field.price': 'From €{amount}/hour',
      'search.noFields': 'No fields match your search.',
      'home.joinGame': 'Join the game',
      'home.availableMatches': 'Available matches',
      'home.realMatchesSoon': 'Real matches coming soon',
      'match.today': 'Today · {time}',
      'match.tomorrow': 'Tomorrow · {time}',
      'match.spots': '{count} spots available',
      'fields.eyebrow': 'Find your pitch',
      'fields.title': 'Football fields',
      'fields.demoData': 'Demonstration data',
      'fields.sample': 'Sample',
      'fields.featuresPending': 'Features and availability have not been verified.',
      'fields.empty': 'There are no demonstration fields available.',
      'matches.eyebrow': 'Join the game',
      'matches.title': 'Available matches',
      'matches.demoContent': 'Demonstration content',
      'matches.visualOnly': 'Visual example; registration and booking are not available.',
      'matches.view': 'View match',
      'matches.empty': 'There are no demonstration matches available.',
      'myMatches.activity': 'Your activity',
      'myMatches.title': 'My matches',
      'myMatches.description': 'Matches linked to your account will appear here when this feature is connected.',
      'myMatches.upcoming': 'Upcoming matches',
      'myMatches.previous': 'Previous matches',
      'myMatches.status': 'Status',
      'myMatches.noUpcoming': 'You have no upcoming matches yet.',
      'myMatches.noRegistrations': 'There are no real registrations connected.',
      'myMatches.noPrevious': 'There are no previous matches yet.',
      'myMatches.noHistory': 'Your history will appear when real information is available.',
      'myTeams.community': 'Your community',
      'myTeams.title': 'My teams',
      'myTeams.description': 'View the teams you save in Pachangón here.',
      'myTeams.emptyTitle': 'You have no saved teams yet',
      'myTeams.emptyDescription': 'Team management is not connected yet.',
      'profile.account': 'Your account',
      'profile.title': 'My profile',
      'profile.name': 'Name',
      'profile.email': 'Email',
      'profile.created': 'Account created',
      'profile.notSpecified': 'Not specified',
      'profile.activity': 'Your activity',
      'profile.demoStats': 'Demonstration statistics',
      'profile.demoDisclaimer': 'These figures are visual examples and do not represent real data from your account.',
      'profile.gamesPlayed': 'Matches played',
      'profile.rating': 'Rating',
      'profile.attendance': 'Attendance',
      'settings.eyebrow': 'Customize your experience',
      'settings.title': 'Settings',
      'settings.description': 'Visual preferences are saved in this browser.',
      'settings.language': 'Language',
      'settings.appearance': 'Appearance',
      'settings.theme': 'Color theme',
      'settings.light': 'Light',
      'settings.dark': 'Dark',
      'settings.system': 'Use device preference',
      'settings.notifications': 'Notifications',
      'settings.activityAlerts': 'Activity alerts',
      'settings.news': 'Pachangón news',
      'messages.loginSuccess': 'You signed in successfully!',
      'messages.logoutSuccess': 'You signed out successfully.',
      'messages.verificationSent': 'We sent you an email to verify your account.',
      'messages.emailFailure': 'The email could not be sent. You can request another one.',
      'messages.verifyBeforeLogin': 'You need to verify your email before signing in.'
    }
  };

  const messageKeys = {
    '¡Has iniciado sesión correctamente!': 'messages.loginSuccess',
    'Has cerrado sesión correctamente.': 'messages.logoutSuccess',
    'Te enviamos un correo para verificar tu cuenta.': 'messages.verificationSent',
    'No se pudo enviar el correo. Puedes solicitar otro.': 'messages.emailFailure',
    'Debes verificar tu correo antes de iniciar sesión.': 'messages.verifyBeforeLogin'
  };

  const languageKey = 'pachangon_lang';
  const themeKey = 'pachangon_theme';
  const themeModeKey = 'pachangon_theme_mode';
  const languageSelects = Array.from(document.querySelectorAll('#language'));
  const languageButtons = Array.from(document.querySelectorAll('.language-switch [data-language]'));
  const themeButtons = Array.from(document.querySelectorAll('.theme-switch [data-theme-choice]'));
  const themeRadios = Array.from(document.querySelectorAll('input[name="theme"]'));
  const systemTheme = window.matchMedia('(prefers-color-scheme: dark)');
  let themeTransitionTimeout;

  let language = localStorage.getItem(languageKey);
  if (language !== 'en' && language !== 'es') {
    language = 'es';
  }

  let themeMode = localStorage.getItem(themeModeKey);
  if (!['light', 'dark', 'system'].includes(themeMode)) {
    themeMode = localStorage.getItem(themeKey) === 'dark' ? 'dark' : 'light';
  }

  function translatePage() {
    const dictionary = translations[language];

    document.documentElement.lang = language;
    document.querySelectorAll('[data-i18n], [data-i18n-en]').forEach((element) => {
      if (language === 'en' && element.dataset.i18nEn) {
        element.textContent = element.dataset.i18nEn;
        return;
      }

      if (!element.dataset.i18n) {
        return;
      }

      let text = dictionary[element.dataset.i18n];
      if (text === undefined) {
        return;
      }
      if (element.dataset.amount) {
        text = text.replace('{amount}', element.dataset.amount);
      }
      if (element.dataset.count) {
        text = text.replace('{count}', element.dataset.count);
      }
      if (element.dataset.time) {
        text = text.replace('{time}', element.dataset.time);
      }
      element.textContent = text;
    });

    document.querySelectorAll('[data-i18n-placeholder]').forEach((element) => {
      const text = dictionary[element.dataset.i18nPlaceholder];
      if (text !== undefined) {
        element.setAttribute('placeholder', text);
      }
    });

    document.querySelectorAll('[data-i18n-aria]').forEach((element) => {
      const text = dictionary[element.dataset.i18nAria];
      if (text !== undefined) {
        element.setAttribute('aria-label', text);
      }
    });

    document.querySelectorAll('[data-i18n-message]').forEach((element) => {
      const key = messageKeys[element.dataset.i18nMessage];
      if (key && dictionary[key]) {
        element.textContent = dictionary[key];
      }
    });

    languageSelects.forEach((select) => {
      select.value = language;
    });

    languageButtons.forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.language === language));
    });

    const title = dictionary[`title.${document.body.dataset.page}`];
    if (title) {
      document.title = title;
    }
  }

  function applyTheme() {
    const isDark = themeMode === 'dark'
      || (themeMode === 'system' && systemTheme.matches);
    const resolvedTheme = isDark ? 'dark' : 'light';

    document.documentElement.classList.toggle('dark', isDark);
    document.documentElement.dataset.theme = resolvedTheme;
    localStorage.setItem(themeKey, resolvedTheme);

    themeButtons.forEach((button) => {
      button.setAttribute('aria-pressed', String(button.dataset.themeChoice === resolvedTheme));
    });

    themeRadios.forEach((radio) => {
      radio.checked = radio.value === themeMode;
    });
  }

  function setLanguage(nextLanguage) {
    if (nextLanguage !== 'en' && nextLanguage !== 'es') {
      return;
    }
    language = nextLanguage;
    localStorage.setItem(languageKey, language);
    translatePage();
    applyTheme();
  }

  function setTheme(nextMode) {
    if (!['light', 'dark', 'system'].includes(nextMode)) {
      return;
    }
    themeMode = nextMode;
    localStorage.setItem(themeModeKey, themeMode);
    document.documentElement.classList.add('theme-transition');
    applyTheme();
    window.clearTimeout(themeTransitionTimeout);
    themeTransitionTimeout = window.setTimeout(() => {
      document.documentElement.classList.remove('theme-transition');
    }, 240);
  }

  languageButtons.forEach((button) => {
    button.addEventListener('click', () => setLanguage(button.dataset.language));
  });

  languageSelects.forEach((select) => {
    select.addEventListener('change', () => setLanguage(select.value));
  });

  themeButtons.forEach((button) => {
    button.addEventListener('click', () => setTheme(button.dataset.themeChoice));
  });

  themeRadios.forEach((radio) => {
    radio.addEventListener('change', () => {
      if (radio.checked) {
        setTheme(radio.value);
      }
    });
  });

  systemTheme.addEventListener('change', () => {
    if (themeMode === 'system') {
      applyTheme();
    }
  });

  translatePage();
  applyTheme();
})();
