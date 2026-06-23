/** Fallback when opening OHIF without ?url=bootstrap (viewer launch always passes bootstrap). */
window.config = {
  routerBasename: '/',
  showStudyList: false,
  extensions: [],
  modes: [],
  defaultDataSourceName: 'medimg',
  dataSources: [
    {
      namespace: '@ohif/extension-default.dataSourcesModule.dicomweb',
      sourceName: 'medimg',
      configuration: {
        friendlyName: 'MedImg Proxy',
        name: 'medimg',
        wadoUriRoot: 'http://127.0.0.1:8002/api/wado/proxy',
        qidoRoot: 'http://127.0.0.1:8002/api/dicom-web/proxy',
        wadoRoot: 'http://127.0.0.1:8002/api/dicom-web/proxy',
        qidoSupportsIncludeField: true,
        supportsReject: false,
        imageRendering: 'wadors',
        thumbnailRendering: 'wadors',
        enableStudyLazyLoad: true,
        supportsFuzzyMatching: false,
        supportsWildcard: true,
        staticWado: true,
        singlepart: 'bulkdata,video',
        bulkDataURI: {
          enabled: true,
          relativeResolution: 'studies',
        },
        omitQuotationForMultipartRequest: true,
      },
    },
  ],
  investigationalUseDialog: {
    option: 'never',
  },
};