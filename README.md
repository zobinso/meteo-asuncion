# meteo-asuncion
Open weather data archive and storm warning research for Asunción, Paraguay. Non-commercial.
Data sources. Paraguay automatic stations: Dirección de Meteorología e Hidrología (DMH/DINAC), https://www.meteorologia.gov.py. Argentina hourly observations: Servicio Meteorológico Nacional (SMN), https://www.smn.gob.ar. Airport reports archive: Iowa Environmental Mesonet, https://mesonet.agron.iastate.edu.

Layout. data/dmh_live/ holds station readings collected by GitHub Actions, one file per UTC day. data/smn/ holds SMN hourly files. data/dmh/ holds earlier exports. The airport archive is data/metar_history.tgz split in two parts (join with cat before unpacking).

This is research, not an official warning. For warnings follow DMH.
